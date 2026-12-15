import csv
import io
import json
import logging
import os
import re
import secrets
import time
from collections import Counter, defaultdict, deque
from typing import Annotated, Literal
from fastapi import FastAPI, Depends, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response, JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy import or_, func
from sqlalchemy.exc import SQLAlchemyError
from sqlmodel import Session, select
from . import config
from .db import get_session
from .auth import current_user, issue_token, require_admin
from .models import Proposal, Audit, Review, CriteriaUpdate, CriteriaAudit, OPD, KategoriBelanja, RincianAnggaran, RincianAnggaranInput, now

from .criteria import get_config, calculate_score, update_config

app = FastAPI(title='PRIORA API', version='0.1.0')
logger = logging.getLogger('uvicorn.error')
origins = os.getenv('BACKEND_CORS_ORIGINS', 'http://localhost:5173,http://127.0.0.1:5173')
try: origins = json.loads(origins)
except ValueError: origins = origins.split(',')
app.add_middleware(CORSMiddleware, allow_origins=[s.strip().rstrip('/') for s in origins],
    allow_methods=['GET', 'POST', 'PATCH', 'PUT', 'DELETE'], allow_headers=['Authorization', 'Content-Type'])
DB = Annotated[Session, Depends(get_session)]
User = Annotated[str, Depends(current_user)]
Admin = Annotated[str, Depends(require_admin)]

@app.exception_handler(SQLAlchemyError)
async def database_error(request, exc):
    driver_error = getattr(exc, 'orig', None)
    sqlstate = getattr(driver_error, 'sqlstate', None)
    diagnostic = getattr(getattr(driver_error, 'diag', None), 'message_primary', None)
    if not diagnostic and driver_error is not None and type(driver_error).__name__ == 'OperationalError':
        diagnostic = str(driver_error).splitlines()[0][:240]
    logger.error('Database request failed: type=%s sqlstate=%s detail=%s',
        type(exc).__name__, sqlstate or '-', diagnostic or (type(driver_error).__name__ if driver_error else 'unknown'))
    return JSONResponse(status_code=503, content={'detail': 'Database belum tersedia. Periksa koneksi dan jalankan inisialisasi database.'})

class Login(BaseModel):
    email: str = Field(max_length=250)
    password: str = Field(max_length=1000)

# Local single-process throttle; use a shared rate limiter when deploying multiple workers.
failures = defaultdict(deque)
@app.post('/api/auth/login')
def login(body: Login, request: Request):
    if not config.ADMIN or not config.PASSWORD or len(config.SECRET) < 32:
        raise HTTPException(503, 'Konfigurasi akun dan SECRET_KEY (minimal 32 karakter) belum lengkap.')
    ip = request.client.host if request.client else 'local'
    attempts = failures[ip]
    while attempts and attempts[0] < time.monotonic() - 300: attempts.popleft()
    if len(attempts) >= 10: raise HTTPException(429, 'Terlalu banyak percobaan. Coba kembali dalam 5 menit.')
    valid_email = secrets.compare_digest(body.email.encode(), config.ADMIN.encode())
    valid_password = secrets.compare_digest(body.password.encode(), config.PASSWORD.encode())
    if not (valid_email and valid_password):
        attempts.append(time.monotonic())
        raise HTTPException(401, 'Email atau kata sandi tidak sesuai.')
    attempts.clear()
    return {'token': issue_token(), 'user': config.ADMIN}

@app.get('/api/health')
def health(): return {'status': 'ok'}

@app.get('/api/me')
def me(user: User): return {'user': user, 'year': config.YEAR, 'is_admin': user == config.ADMIN}

@app.get('/api/options')
def options(db: DB, user: User, year: int = config.YEAR):
    rows = db.exec(select(Proposal).where(Proposal.year == year)).all()
    return {'districts': sorted({p.district for p in rows}), 'villages': sorted({p.village for p in rows}),
        'opds': sorted({p.opd for p in rows if p.opd}), 'years': sorted(set(db.exec(select(Proposal.year)).all()) | {config.YEAR}),
        'weights': {c['key']: c['weight'] for c in get_config(db, year).items}}

@app.get('/api/pagu-opd')
def pagu_opd(db: DB, user: User, year: int = Query(config.YEAR, ge=2020, le=2100),
    jenis: str = '', q_opd: str = ''):
    opd_stmt = select(OPD)
    if q_opd.strip():
        needle = '%' + q_opd.strip().replace('%', '\\%').replace('_', '\\_') + '%'
        opd_stmt = opd_stmt.where(or_(OPD.nama_opd.ilike(needle, escape='\\'), OPD.kode_opd.ilike(needle, escape='\\')))
    opds = db.exec(opd_stmt.order_by(OPD.id)).all()
    category_stmt = select(KategoriBelanja)
    all_categories = db.exec(category_stmt.order_by(KategoriBelanja.id)).all()
    categories = [c for c in all_categories if not jenis or jenis == 'ALL' or c.kelompok == jenis]
    totals = db.exec(select(RincianAnggaran.opd_id, RincianAnggaran.kategori_belanja_id,
        func.sum(RincianAnggaran.nilai), func.count(RincianAnggaran.id)).where(RincianAnggaran.tahun == year,
            RincianAnggaran.kategori_belanja_id.in_([c.id for c in categories]))
        .group_by(RincianAnggaran.opd_id, RincianAnggaran.kategori_belanja_id)).all()
    matrix = {(opd_id, category_id): {'total': int(value or 0), 'count': int(count or 0)}
        for opd_id, category_id, value, count in totals}
    by_opd = {opd.id: sum(cell['total'] for (oid, _), cell in matrix.items() if oid == opd.id) for opd in opds}
    by_opd_counts = {opd.id: sum(cell['count'] for (oid, _), cell in matrix.items() if oid == opd.id) for opd in opds}
    by_category = {category.id: sum(cell['total'] for (_, cid), cell in matrix.items() if cid == category.id) for category in categories}
    by_category_counts = {category.id: sum(cell['count'] for (_, cid), cell in matrix.items() if cid == category.id) for category in categories}
    total_records = db.exec(select(func.count(RincianAnggaran.id)).where(RincianAnggaran.tahun == year)).one()
    return {'year': year, 'opds': [{'id': o.id, 'nama': o.nama_opd, 'kode': o.kode_opd,
        'values': {str(c.id): matrix.get((o.id, c.id), {'total': 0, 'count': 0})['total'] for c in categories},
        'subtotal': by_opd[o.id], 'item_count': by_opd_counts[o.id],
        'kategori_count': sum(1 for c in categories if matrix.get((o.id, c.id), {}).get('count', 0))} for o in opds],
        'categories': [{'id': c.id, 'kategori': c.kategori, 'kelompok': c.kelompok,
            'subtotal': by_category[c.id], 'item_count': by_category_counts[c.id]} for c in categories],
        'grand_total': sum(by_opd.values()), 'grand_count': sum(by_opd_counts.values()), 'total_all_records': total_records,
        'all_jenis': list(dict.fromkeys(c.kelompok for c in all_categories)),
        'all_opds': [{'id': o.id, 'nama': o.nama_opd, 'kode': o.kode_opd} for o in db.exec(select(OPD).order_by(OPD.id)).all()],
        'all_categories': [{'id': c.id, 'kategori': c.kategori, 'kelompok': c.kelompok} for c in all_categories],
        'current_jenis': jenis or 'ALL', 'q_opd': q_opd}

@app.get('/api/rincian-anggaran')
def list_rincian(db: DB, user: User, year: int = Query(config.YEAR, ge=2020, le=2100),
    opd_id: int | None = Query(None, ge=1), kategori_id: int | None = Query(None, ge=1), q: str = '',
    page: int = Query(1, ge=1), size: int = Query(10, ge=1, le=100)):
    stmt = select(RincianAnggaran, OPD.nama_opd, KategoriBelanja.kategori).join(OPD).join(KategoriBelanja).where(RincianAnggaran.tahun == year)
    if opd_id: stmt = stmt.where(RincianAnggaran.opd_id == opd_id)
    if kategori_id: stmt = stmt.where(RincianAnggaran.kategori_belanja_id == kategori_id)
    if q.strip():
        needle = '%' + q.strip().replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_') + '%'
        stmt = stmt.where(or_(RincianAnggaran.uraian.ilike(needle, escape='\\'),
            RincianAnggaran.uraian_belanja.ilike(needle, escape='\\'), RincianAnggaran.tags.ilike(needle, escape='\\')))
    total = db.exec(select(func.count()).select_from(stmt.subquery())).one()
    rows = db.exec(stmt.order_by(RincianAnggaran.id.desc()).offset((page - 1) * size).limit(size)).all()
    return {'items': [{'id': r.id, 'opd_id': r.opd_id, 'opd': opd, 'kategori_belanja_id': r.kategori_belanja_id,
        'kategori': kategori, 'uraian': r.uraian, 'uraian_belanja': r.uraian_belanja,
        'nilai': r.nilai, 'tags': r.tags, 'tahun': r.tahun} for r, opd, kategori in rows],
        'total': total, 'page': page, 'size': size}

def validate_rincian_refs(db, body):
    if not db.get(OPD, body.opd_id): raise HTTPException(422, 'Perangkat daerah tidak ditemukan.')
    if not db.get(KategoriBelanja, body.kategori_belanja_id): raise HTTPException(422, 'Kategori belanja tidak ditemukan.')

@app.post('/api/rincian-anggaran')
def create_rincian(body: RincianAnggaranInput, db: DB, user: User):
    if not body.uraian.strip(): raise HTTPException(422, 'Uraian rincian wajib diisi.')
    validate_rincian_refs(db, body)
    values = body.model_dump()
    values['uraian'] = body.uraian.strip(); values['uraian_belanja'] = body.uraian_belanja.strip(); values['tags'] = body.tags.strip()
    row = RincianAnggaran(**values)
    db.add(row); db.commit(); db.refresh(row)
    return {'id': row.id, 'message': 'Rincian anggaran berhasil ditambahkan.'}

@app.put('/api/rincian-anggaran/{id}')
def update_rincian(id: int, body: RincianAnggaranInput, db: DB, user: User):
    row = db.get(RincianAnggaran, id)
    if not row: raise HTTPException(404, 'Rincian anggaran tidak ditemukan.')
    if not body.uraian.strip(): raise HTTPException(422, 'Uraian rincian wajib diisi.')
    validate_rincian_refs(db, body)
    for key, value in body.model_dump().items():
        setattr(row, key, value.strip() if key in {'uraian', 'uraian_belanja', 'tags'} else value)
    db.add(row); db.commit()
    return {'message': 'Rincian anggaran berhasil diperbarui.'}

@app.delete('/api/rincian-anggaran/{id}')
def delete_rincian(id: int, db: DB, user: User):
    row = db.get(RincianAnggaran, id)
    if not row: raise HTTPException(404, 'Rincian anggaran tidak ditemukan.')
    db.delete(row); db.commit()
    return {'message': 'Rincian anggaran berhasil dihapus.'}

@app.get('/api/dashboard')
def dashboard(db: DB, user: User, year: int = config.YEAR):
    rows = db.exec(select(Proposal).where(Proposal.year == year)).all()
    return {'total': len(rows), 'categories': dict(Counter(p.category for p in rows)),
        'districts': dict(Counter(p.district for p in rows)), 'villages': len({p.village for p in rows}),
        'missing_opd': sum(not p.opd for p in rows),
        'reviewed': sum(p.completeness != 'Belum diperiksa' or p.feasibility != 'Belum diperiksa' for p in rows),
        'recommended': sum(p.decision == 'Direkomendasikan' for p in rows),
        'decisions': dict(Counter(p.decision for p in rows)),
        'recent': db.exec(select(Audit).join(Proposal, Audit.proposal_id == Proposal.id)
            .where(Proposal.year == year, Audit.action.in_(['Verifikasi diperbarui', 'Kriteria penilaian diperbarui'])).order_by(Audit.id.desc()).limit(5)).all()}

def filtered(year, q='', category='', district='', village='', opd='', status='', missing_opd=False):
    stmt = select(Proposal).where(Proposal.year == year)
    if q.strip():
        needle = '%' + q.strip().replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_') + '%'
        stmt = stmt.where(or_(*(c.ilike(needle, escape='\\') for c in
            [Proposal.source_id, Proposal.description, Proposal.dictionary, Proposal.address, Proposal.proposer])))
    for col, value in [(Proposal.category, category), (Proposal.district, district), (Proposal.village, village), (Proposal.opd, opd)]:
        if value: stmt = stmt.where(col == value)
    if status == 'Belum diverifikasi':
        stmt = stmt.where(Proposal.completeness == 'Belum diperiksa', Proposal.feasibility == 'Belum diperiksa')
    elif status: stmt = stmt.where(Proposal.decision == status)
    if missing_opd: stmt = stmt.where(Proposal.opd == '')
    return stmt

@app.get('/api/proposals')
def proposals(db: DB, user: User, year: int = config.YEAR, q: str = '', category: str = '',
    district: str = '', village: str = '', opd: str = '', status: str = '', missing_opd: bool = False,
    page: int = Query(1, ge=1), size: int = Query(15, ge=1, le=100), sort: Literal['id', 'score'] = 'id'):
    stmt = filtered(year, q, category, district, village, opd, status, missing_opd)
    total = db.exec(select(func.count()).select_from(stmt.subquery())).one()
    order = [Proposal.score.desc().nullslast(), Proposal.id] if sort == 'score' else [Proposal.id]
    rows = db.exec(stmt.order_by(*order).offset((page-1)*size).limit(size)).all()
    return {'items': [p.model_dump(exclude={'source'}) for p in rows], 'total': total, 'page': page, 'size': size}

@app.get('/api/proposals/export')
def export(db: DB, user: User, year: int = config.YEAR, q: str = '', category: str = '',
    district: str = '', village: str = '', opd: str = '', status: str = '', missing_opd: bool = False):
    rows = db.exec(filtered(year, q, category, district, village, opd, status, missing_opd).order_by(Proposal.id)).all()
    out = io.StringIO(); writer = csv.writer(out)
    writer.writerow(['ID Usulan', 'Tahun', 'Jenis', 'Kamus', 'Usulan', 'Alamat', 'Kecamatan', 'Kelurahan',
        'OPD', 'Kelengkapan', 'Kelayakan', 'Keputusan', 'Skor', 'Biaya', 'Penerima manfaat', 'Bukti', 'Catatan'])
    def safe(v):
        s = '' if v is None else str(v)
        return "'" + s if s.lstrip().startswith(('=', '+', '-', '@')) or s.startswith(('\t','\r','\n')) else s
    for p in rows:
        writer.writerow([safe(x) for x in [p.source_id,p.year,p.category,p.dictionary,p.description,p.address,
            p.district,p.village,p.opd,p.completeness,p.feasibility,p.decision,p.score,p.cost,p.beneficiaries,p.evidence,p.notes]])
    return Response('\ufeff' + out.getvalue(), media_type='text/csv; charset=utf-8',
        headers={'Content-Disposition': f'attachment; filename="priora-musrenbang-{year}.csv"'})

def get_proposal(db, id, lock=False):
    stmt = select(Proposal).where(Proposal.id == id)
    if lock: stmt = stmt.with_for_update()
    row = db.exec(stmt).first()
    if not row: raise HTTPException(404, 'Usulan tidak ditemukan.')
    return row

def norm(s): return re.sub(r'\s+', ' ', s.strip().lower())

@app.get('/api/proposals/{id}')
def detail(id: int, db: DB, user: User):
    p = get_proposal(db, id)
    others = db.exec(select(Proposal).where(Proposal.year == p.year, Proposal.village == p.village, Proposal.id != p.id)).all()
    candidates = [ {'id': o.id, 'source_id': o.source_id, 'dictionary': o.dictionary,
        'relation': 'Calon duplikasi' if norm(o.dictionary) == norm(p.dictionary) else 'Periksa keterkaitan'}
        for o in others if norm(o.address) == norm(p.address) and norm(o.description) == norm(p.description)]
    return {'proposal': p.model_dump(exclude={'source'}), 'history': db.exec(select(Audit).where(Audit.proposal_id == id, Audit.action.in_(['Verifikasi diperbarui', 'Kriteria penilaian diperbarui'])).order_by(Audit.id.desc())).all(),
        'candidates': candidates, 'criteria': get_config(db, p.year)}

@app.patch('/api/proposals/{id}')
def review(id: int, body: Review, db: DB, user: User):
    year = db.exec(select(Proposal.year).where(Proposal.id == id)).first()
    if year is None: raise HTTPException(404, 'Usulan tidak ditemukan.')
    criteria = get_config(db, year, lock=True)
    if body.criteria_version != criteria.version:
        raise HTTPException(409, 'Kriteria penilaian sudah berubah. Muat ulang detail sebelum menyimpan.')
    p = get_proposal(db, id, lock=True)
    if p.version != body.version: raise HTTPException(409, 'Usulan sudah berubah. Muat ulang detail sebelum menyimpan.')
    if len(body.reason.strip()) < 5: raise HTTPException(422, 'Alasan perubahan minimal 5 karakter.')
    keys = {c['key'] for c in criteria.items}
    if set(body.scores) - keys:
        raise HTTPException(422, 'Nilai berisi kriteria yang tidak dikenal.')
    scores = {key: body.scores.get(key) for key in keys}
    score = calculate_score(scores, criteria.items)
    if any(v is not None for v in scores.values()) and len(body.evidence.strip()) < 5:
        raise HTTPException(422, 'Isi bukti atau dasar penilaian sebelum memberi skor.')
    if body.decision == 'Direkomendasikan' and (body.feasibility != 'Layak' or body.completeness != 'Lengkap' or not body.opd.strip() or score is None):
        raise HTTPException(422, 'Rekomendasi memerlukan data lengkap, layak, OPD tujuan, dan seluruh skor.')
    values = body.model_dump(exclude={'version','criteria_version','reason'})
    values.update(opd=body.opd.strip(), score=score, scores=scores)
    changes = {k: {'before': getattr(p,k), 'after': v} for k,v in values.items() if getattr(p,k) != v}
    if not changes: return {'proposal': p.model_dump(exclude={'source'}), 'message': 'Tidak ada perubahan.'}
    changes['criteria'] = {'before': None, 'after': {'version': criteria.version, 'items': criteria.items}}
    for k,v in values.items(): setattr(p,k,v)
    p.updated_at = now(); p.version += 1
    db.add(p)
    db.add(Audit(proposal_id=id, actor=user, action='Verifikasi diperbarui', reason=body.reason.strip(), changes=changes))
    db.commit(); db.refresh(p)
    return {'proposal': p.model_dump(exclude={'source'}), 'message': 'Verifikasi berhasil disimpan.'}


@app.get('/api/settings/criteria')
def criteria_settings(db: DB, user: User, year: int = Query(config.YEAR, ge=2020, le=2100)):
    return {'config': get_config(db, year), 'can_edit': user == config.ADMIN,
        'history': db.exec(select(CriteriaAudit).where(CriteriaAudit.year == year).order_by(CriteriaAudit.id.desc()).limit(20)).all()}

@app.patch('/api/settings/criteria')
def save_criteria(body: CriteriaUpdate, db: DB, admin: Admin, year: int = Query(config.YEAR, ge=2020, le=2100)):
    return update_config(db, year, body, admin)
