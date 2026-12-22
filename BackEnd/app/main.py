import csv
import io
import json
import logging
import os
import re
import secrets
import time
from collections import Counter, defaultdict, deque
from contextlib import asynccontextmanager
from typing import Annotated, Literal
from urllib.parse import urlencode
from fastapi import FastAPI, Depends, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response, JSONResponse, RedirectResponse
from pydantic import BaseModel, Field
from sqlalchemy import or_, func
from sqlalchemy.exc import SQLAlchemyError
from sqlmodel import Session, select
from . import config
from .db import engine, get_session
from .auth import (
    ROLE_LABELS,
    current_user,
    ensure_default_admin,
    exchange_google_code,
    issue_oauth_state,
    issue_token,
    require_admin,
    require_roles,
    verify_oauth_state,
)
from .models import (
    Audit,
    CriteriaAudit,
    CriteriaUpdate,
    KategoriBelanja,
    OPD,
    Proposal,
    ProposalCreate,
    ProposalValidation,
    Review,
    RincianAnggaran,
    RincianAnggaranInput,
    User as UserModel,
    UserInput,
    now,
)

from .criteria import get_config, calculate_score, update_config

@asynccontextmanager
async def lifespan(_app: FastAPI):
    try:
        with Session(engine) as db:
            ensure_default_admin(db)
    except SQLAlchemyError:
        pass
    yield

app = FastAPI(title='PRIORA API', version='0.1.0', lifespan=lifespan)
logger = logging.getLogger('uvicorn.error')
origins = os.getenv('BACKEND_CORS_ORIGINS', 'http://localhost:5173,http://127.0.0.1:5173')
try: origins = json.loads(origins)
except ValueError: origins = origins.split(',')
app.add_middleware(CORSMiddleware, allow_origins=[s.strip().rstrip('/') for s in origins],
    allow_methods=['GET', 'POST', 'PATCH', 'PUT', 'DELETE'], allow_headers=['Authorization', 'Content-Type'])
DB = Annotated[Session, Depends(get_session)]
User = Annotated[UserModel, Depends(current_user)]
Admin = Annotated[UserModel, Depends(require_admin)]
BidangOrAdmin = Annotated[UserModel, Depends(require_roles('admin', 'bidang'))]
ProposerOrAdmin = Annotated[UserModel, Depends(require_roles('admin', 'kelurahan', 'kecamatan'))]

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

def _auth_error_redirect(message: str) -> RedirectResponse:
    return RedirectResponse(f'{config.FRONTEND_URL}/?{urlencode({"auth_error": message})}', status_code=302)

@app.get('/api/auth/google/login')
def google_login(request: Request):
    if not config.GOOGLE_CLIENT_ID or not config.GOOGLE_CLIENT_SECRET or len(config.SECRET) < 32:
        raise HTTPException(503, 'Konfigurasi Google OAuth dan SECRET_KEY (minimal 32 karakter) belum lengkap.')
    redirect_uri = config.GOOGLE_REDIRECT_URI or str(request.url_for('google_callback'))
    params = urlencode({
        'client_id': config.GOOGLE_CLIENT_ID,
        'redirect_uri': redirect_uri,
        'response_type': 'code',
        'scope': 'openid email profile',
        'state': issue_oauth_state(),
        'prompt': 'select_account',
    })
    return RedirectResponse(f'https://accounts.google.com/o/oauth2/v2/auth?{params}', status_code=302)

@app.get('/api/auth/google/callback', name='google_callback')
@app.get('/oauthcallback', include_in_schema=False)
def google_callback(request: Request, db: DB, code: str = '', state: str = '', error: str = ''):
    if error:
        return _auth_error_redirect('Login Google dibatalkan atau ditolak.')
    if not code or not verify_oauth_state(state):
        return _auth_error_redirect('Sesi login Google tidak valid atau kedaluwarsa. Silakan coba lagi.')
    redirect_uri = config.GOOGLE_REDIRECT_URI or str(request.url_for('google_callback'))
    try:
        profile = exchange_google_code(code, redirect_uri)
    except HTTPException as exc:
        return _auth_error_redirect(str(exc.detail))
    email = str(profile.get('email') or '').strip().lower()
    if not email or not profile.get('email_verified'):
        return _auth_error_redirect('Email Google tidak terverifikasi.')
    user = db.exec(select(UserModel).where(func.lower(UserModel.email) == email)).first()
    if not user:
        return _auth_error_redirect(f'Email {email} belum terdaftar di database PRIORA. Hubungi administrator.')
    if not user.is_active:
        return _auth_error_redirect(f'Akun {email} sedang dinonaktifkan. Hubungi administrator.')
    google_name = str(profile.get('name') or '').strip()
    if google_name and not user.name:
        user.name = google_name[:250]
        user.updated_at = now()
        db.add(user)
        db.commit()
        db.refresh(user)
    token = issue_token(user)
    return RedirectResponse(f'{config.FRONTEND_URL}/#token={token}', status_code=302)

@app.get('/api/health')
def health(): return {'status': 'ok'}

@app.get('/api/me')
def me(user: User):
    return {
        'user': user.email,
        'name': user.name or user.email,
        'role': user.role,
        'role_label': ROLE_LABELS.get(user.role, user.role),
        'district': user.district,
        'village': user.village,
        'year': config.YEAR,
        'is_admin': user.role == 'admin',
    }

@app.get('/api/options')
def options(db: DB, user: User, year: int = config.YEAR):
    rows = db.exec(select(Proposal).where(Proposal.year == year)).all()
    return {'districts': sorted({p.district for p in rows}), 'villages': sorted({p.village for p in rows}),
        'opds': sorted({p.opd for p in rows if p.opd}), 'years': sorted(set(db.exec(select(Proposal.year)).all()) | {config.YEAR}),
        'weights': {c['key']: c['weight'] for c in get_config(db, year).items}}

@app.get('/api/pagu-opd')
def pagu_opd(db: DB, user: BidangOrAdmin, year: int = Query(config.YEAR, ge=2020, le=2100),
    jenis: str = '', q_opd: str = ''):
    opd_stmt = select(OPD)
    if q_opd.strip():
        needle = '%' + q_opd.strip().replace('%', '\\%').replace('_', '\\_') + '%'
        opd_stmt = opd_stmt.where(or_(OPD.nama_opd.ilike(needle, escape='\\'), OPD.kode_opd.ilike(needle, escape='\\')))
    opds = db.exec(opd_stmt.order_by(OPD.kode_opd, OPD.nama_opd)).all()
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
    criteria = get_config(db, year)
    return {'year': year, 'criteria': {'version': criteria.version, 'items': criteria.items}, 'opds': [{'id': o.id, 'nama': o.nama_opd, 'kode': o.kode_opd,
        'values': {str(c.id): matrix.get((o.id, c.id), {'total': 0, 'count': 0})['total'] for c in categories},
        'subtotal': by_opd[o.id], 'item_count': by_opd_counts[o.id],
        'kategori_count': sum(1 for c in categories if matrix.get((o.id, c.id), {}).get('count', 0))} for o in opds],
        'categories': [{'id': c.id, 'kategori': c.kategori, 'kelompok': c.kelompok,
            'subtotal': by_category[c.id], 'item_count': by_category_counts[c.id]} for c in categories],
        'grand_total': sum(by_opd.values()), 'grand_count': sum(by_opd_counts.values()), 'total_all_records': total_records,
        'all_jenis': list(dict.fromkeys(c.kelompok for c in all_categories)),
        'all_opds': [{'id': o.id, 'nama': o.nama_opd, 'kode': o.kode_opd} for o in db.exec(select(OPD).order_by(OPD.kode_opd, OPD.nama_opd)).all()],
        'all_categories': [{'id': c.id, 'kategori': c.kategori, 'kelompok': c.kelompok} for c in all_categories],
        'current_jenis': jenis or 'ALL', 'q_opd': q_opd}

@app.get('/api/rincian-anggaran')
def list_rincian(db: DB, user: BidangOrAdmin, year: int = Query(config.YEAR, ge=2020, le=2100),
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
        'nilai': r.nilai, 'tags': r.tags, 'tahun': r.tahun, 'scores': r.scores,
        'score': r.score, 'criteria_version': r.criteria_version} for r, opd, kategori in rows],
        'total': total, 'page': page, 'size': size}

def validate_rincian_refs(db, body):
    if not db.get(OPD, body.opd_id): raise HTTPException(422, 'Perangkat daerah tidak ditemukan.')
    if not db.get(KategoriBelanja, body.kategori_belanja_id): raise HTTPException(422, 'Kategori belanja tidak ditemukan.')

def rincian_values(db, body):
    criteria = get_config(db, body.tahun, lock=True)
    if body.criteria_version != criteria.version:
        raise HTTPException(409, 'Kriteria prioritas sudah berubah. Muat ulang rincian sebelum menyimpan.')
    keys = {item['key'] for item in criteria.items}
    if set(body.scores) - keys:
        raise HTTPException(422, 'Nilai berisi kriteria prioritas yang tidak dikenal.')
    scores = {key: body.scores.get(key) for key in keys}
    values = body.model_dump()
    values.update(scores=scores, score=calculate_score(scores, criteria.items), criteria_version=criteria.version)
    return values

@app.post('/api/rincian-anggaran')
def create_rincian(body: RincianAnggaranInput, db: DB, user: BidangOrAdmin):
    if not body.uraian.strip(): raise HTTPException(422, 'Uraian rincian wajib diisi.')
    validate_rincian_refs(db, body)
    values = rincian_values(db, body)
    values['uraian'] = body.uraian.strip(); values['uraian_belanja'] = body.uraian_belanja.strip(); values['tags'] = body.tags.strip()
    row = RincianAnggaran(**values)
    db.add(row); db.commit(); db.refresh(row)
    return {'id': row.id, 'message': 'Rincian anggaran berhasil ditambahkan.'}

@app.put('/api/rincian-anggaran/{id}')
def update_rincian(id: int, body: RincianAnggaranInput, db: DB, user: BidangOrAdmin):
    row = db.get(RincianAnggaran, id)
    if not row: raise HTTPException(404, 'Rincian anggaran tidak ditemukan.')
    if not body.uraian.strip(): raise HTTPException(422, 'Uraian rincian wajib diisi.')
    validate_rincian_refs(db, body)
    for key, value in rincian_values(db, body).items():
        setattr(row, key, value.strip() if key in {'uraian', 'uraian_belanja', 'tags'} else value)
    db.add(row); db.commit()
    return {'message': 'Rincian anggaran berhasil diperbarui.'}

@app.delete('/api/rincian-anggaran/{id}')
def delete_rincian(id: int, db: DB, user: BidangOrAdmin):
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
            .where(Proposal.year == year, Audit.action.in_(['Verifikasi diperbarui', 'Validasi diperbarui', 'Usulan ditambahkan', 'Kriteria penilaian diperbarui'])).order_by(Audit.id.desc()).limit(5)).all()}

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
    return {'proposal': p.model_dump(exclude={'source'}), 'history': db.exec(select(Audit).where(Audit.proposal_id == id, Audit.action.in_(['Verifikasi diperbarui', 'Validasi diperbarui', 'Usulan ditambahkan', 'Kriteria penilaian diperbarui'])).order_by(Audit.id.desc())).all(),
        'candidates': candidates, 'criteria': get_config(db, p.year)}

@app.post('/api/proposals')
def create_proposal(body: ProposalCreate, db: DB, user: ProposerOrAdmin):
    district = user.district.strip() if user.role in {'kelurahan', 'kecamatan'} and user.district.strip() else body.district.strip()
    village = user.village.strip() if user.role == 'kelurahan' and user.village.strip() else body.village.strip()
    if not district:
        raise HTTPException(422, 'Kecamatan wajib diisi.')
    if user.role == 'kelurahan' and not village:
        raise HTTPException(422, 'Kelurahan wajib diisi.')
    prefix = 'KEC' if user.role == 'kecamatan' else 'USR'
    source_id = f'{prefix}-{body.year}-{int(now().timestamp() * 1000)}'
    initial_validation = (
        'Disetujui Kelurahan' if user.role == 'kelurahan'
        else 'Disetujui Kecamatan' if user.role == 'kecamatan'
        else 'Belum divalidasi'
    )
    row = Proposal(
        source_id=source_id,
        year=body.year,
        submitted_date=now().strftime('%Y-%m-%d'),
        proposer=body.proposer.strip(),
        dictionary=body.dictionary.strip(),
        description=body.description.strip(),
        address=body.address.strip(),
        district=district,
        village=village,
        category=body.category,
        cost=body.cost,
        beneficiaries=body.beneficiaries,
        notes=body.notes.strip(),
        validation_status=initial_validation,
    )
    db.add(row)
    db.flush()
    db.add(Audit(
        proposal_id=row.id,
        actor=user.email,
        action='Usulan ditambahkan',
        reason=f'Input usulan oleh {ROLE_LABELS.get(user.role, user.role)}',
        changes={'source_id': {'before': None, 'after': source_id}, 'validation_status': {'before': None, 'after': initial_validation}},
    ))
    db.commit()
    db.refresh(row)
    return {'proposal': row.model_dump(exclude={'source'}), 'message': 'Usulan berhasil ditambahkan.'}

@app.patch('/api/proposals/{id}/validate')
def validate_proposal(id: int, body: ProposalValidation, db: DB, user: ProposerOrAdmin):
    p = get_proposal(db, id, lock=True)
    if p.version != body.version:
        raise HTTPException(409, 'Usulan sudah berubah. Muat ulang detail sebelum menyimpan.')
    if user.role == 'kelurahan':
        if user.village.strip() and norm(p.village) != norm(user.village):
            raise HTTPException(403, 'Anda hanya dapat memvalidasi usulan pada kelurahan Anda.')
        if body.validation_status not in {'Disetujui Kelurahan', 'Perlu perbaikan', 'Ditolak'}:
            raise HTTPException(422, 'Status validasi kelurahan tidak sesuai.')
    elif user.role == 'kecamatan':
        if user.district.strip() and norm(p.district) != norm(user.district):
            raise HTTPException(403, 'Anda hanya dapat memvalidasi usulan pada kecamatan Anda.')
        if body.validation_status not in {'Disetujui Kecamatan', 'Perlu perbaikan', 'Ditolak'}:
            raise HTTPException(422, 'Status validasi kecamatan tidak sesuai.')
    changes = {}
    if p.validation_status != body.validation_status:
        changes['validation_status'] = {'before': p.validation_status, 'after': body.validation_status}
    notes = body.validation_notes.strip()
    if p.validation_notes != notes:
        changes['validation_notes'] = {'before': p.validation_notes, 'after': notes}
    if not changes:
        return {'proposal': p.model_dump(exclude={'source'}), 'message': 'Tidak ada perubahan validasi.'}
    p.validation_status = body.validation_status
    p.validation_notes = notes
    p.updated_at = now()
    p.version += 1
    db.add(p)
    db.add(Audit(proposal_id=id, actor=user.email, action='Validasi diperbarui', reason=body.reason.strip(), changes=changes))
    db.commit()
    db.refresh(p)
    return {'proposal': p.model_dump(exclude={'source'}), 'message': 'Validasi usulan berhasil disimpan.'}

@app.patch('/api/proposals/{id}')
def review(id: int, body: Review, db: DB, user: BidangOrAdmin):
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
    db.add(Audit(proposal_id=id, actor=user.email, action='Verifikasi diperbarui', reason=body.reason.strip(), changes=changes))
    db.commit(); db.refresh(p)
    return {'proposal': p.model_dump(exclude={'source'}), 'message': 'Verifikasi berhasil disimpan.'}


@app.get('/api/settings/criteria')
def criteria_settings(db: DB, user: User, year: int = Query(config.YEAR, ge=2020, le=2100)):
    return {'config': get_config(db, year), 'can_edit': user.role == 'admin',
        'history': db.exec(select(CriteriaAudit).where(CriteriaAudit.year == year).order_by(CriteriaAudit.id.desc()).limit(20)).all()}

@app.patch('/api/settings/criteria')
def save_criteria(body: CriteriaUpdate, db: DB, admin: Admin, year: int = Query(config.YEAR, ge=2020, le=2100)):
    return update_config(db, year, body, admin.email)

@app.get('/api/users')
def list_users(db: DB, admin: Admin):
    rows = db.exec(select(UserModel).order_by(UserModel.id)).all()
    return {'items': [{'id': u.id, 'email': u.email, 'name': u.name, 'role': u.role,
        'role_label': ROLE_LABELS.get(u.role, u.role), 'district': u.district, 'village': u.village,
        'is_active': u.is_active, 'created_at': u.created_at} for u in rows]}

@app.post('/api/users')
def create_user(body: UserInput, db: DB, admin: Admin):
    email = body.email.strip().lower()
    if '@' not in email:
        raise HTTPException(422, 'Format email tidak valid.')
    if db.exec(select(UserModel).where(func.lower(UserModel.email) == email)).first():
        raise HTTPException(409, 'Email sudah terdaftar.')
    user = UserModel(
        email=email,
        name=body.name.strip(),
        role=body.role,
        district=body.district.strip(),
        village=body.village.strip(),
        is_active=body.is_active,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return {'id': user.id, 'message': 'Pengguna berhasil ditambahkan.'}

@app.patch('/api/users/{id}')
def update_user(id: int, body: UserInput, db: DB, admin: Admin):
    user = db.get(UserModel, id)
    if not user:
        raise HTTPException(404, 'Pengguna tidak ditemukan.')
    if user.id == admin.id and (not body.is_active or body.role != 'admin'):
        raise HTTPException(422, 'Anda tidak dapat menonaktifkan atau menurunkan peran akun Anda sendiri.')
    email = body.email.strip().lower()
    if '@' not in email:
        raise HTTPException(422, 'Format email tidak valid.')
    dup = db.exec(select(UserModel).where(func.lower(UserModel.email) == email, UserModel.id != id)).first()
    if dup:
        raise HTTPException(409, 'Email sudah digunakan oleh pengguna lain.')
    user.email = email
    user.name = body.name.strip()
    user.role = body.role
    user.district = body.district.strip()
    user.village = body.village.strip()
    user.is_active = body.is_active
    user.updated_at = now()
    db.add(user)
    db.commit()
    return {'message': 'Data pengguna berhasil diperbarui.'}

@app.delete('/api/users/{id}')
def delete_user(id: int, db: DB, admin: Admin):
    user = db.get(UserModel, id)
    if not user:
        raise HTTPException(404, 'Pengguna tidak ditemukan.')
    if user.id == admin.id:
        raise HTTPException(422, 'Anda tidak dapat menghapus akun Anda sendiri.')
    db.delete(user)
    db.commit()
    return {'message': 'Pengguna berhasil dihapus.'}
