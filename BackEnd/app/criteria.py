from decimal import Decimal, ROUND_HALF_UP
from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from sqlmodel import select
from .models import CriteriaConfig, CriteriaAudit, Proposal, RincianAnggaran, Audit, now

DEFAULT_CRITERIA = [
    {'key': 'urgency', 'name': 'Urgensi masalah', 'weight': '30', 'description': ''},
    {'key': 'benefit', 'name': 'Manfaat terverifikasi', 'weight': '25', 'description': ''},
    {'key': 'equity', 'name': 'Kesenjangan & kelompok rentan', 'weight': '20', 'description': ''},
    {'key': 'alignment', 'name': 'Keselarasan prioritas', 'weight': '15', 'description': ''},
    {'key': 'sustainability', 'name': 'Keberlanjutan manfaat', 'weight': '10', 'description': ''},
]

def get_config(db, year, lock=False):
    # Called before any writes or proposal locks. Seed once, never overwrite configuration.
    if db.get(CriteriaConfig, year) is None:
        db.add(CriteriaConfig(year=year, items=[dict(c) for c in DEFAULT_CRITERIA]))
        try:
            db.commit()
        except IntegrityError:
            db.rollback()  # Another request initialized the same year.
    query = select(CriteriaConfig).where(CriteriaConfig.year == year)
    if lock:
        query = query.with_for_update().execution_options(populate_existing=True)
    return db.exec(query).one()

def calculate_score(scores, items):
    if any(scores.get(c['key']) is None for c in items):
        return None
    value = sum(Decimal(scores[c['key']]) / Decimal(5) * Decimal(str(c['weight'])) for c in items)
    return float(value.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP))

def update_config(db, year, body, actor):
    current = get_config(db, year, lock=True)
    if current.version != body.version:
        raise HTTPException(409, 'Kriteria sudah berubah. Muat ulang pengaturan sebelum menyimpan.')
    items = [c.model_dump(mode='json') for c in body.items]
    for c in items:
        c['name'] = c['name'].strip()
        c['description'] = c['description'].strip()
    if any(not c['name'] for c in items) or len(body.reason.strip()) < 5:
        raise HTTPException(422, 'Nama kriteria wajib diisi dan alasan minimal 5 karakter.')
    if len({c['key'] for c in items}) != len(items) or len({c['name'].casefold() for c in items}) != len(items):
        raise HTTPException(422, 'Kode dan nama kriteria tidak boleh berulang.')
    if sum(Decimal(c['weight']) for c in items) != Decimal(100):
        raise HTTPException(422, 'Total bobot seluruh kriteria harus tepat 100%.')
    if not {c['key'] for c in current.items}.issubset({c['key'] for c in items}):
        raise HTTPException(422, 'Kriteria yang sudah tersimpan tidak boleh dihapus atau diganti kodenya.')
    if items == current.items:
        return {'config': current, 'affected': 0, 'reset_recommendations': 0}
    before = current.items
    current.items = items
    current.version += 1
    current.updated_at = now()
    db.add(current)
    db.add(CriteriaAudit(year=year, version=current.version, actor=actor, reason=body.reason.strip(), before=before, after=items))
    rows = db.exec(select(Proposal).where(Proposal.year == year).order_by(Proposal.id).with_for_update()).all()
    affected = reset = 0
    for p in rows:
        # Unassessed proposals have no values to recalculate.
        if not p.scores and p.score is None and p.decision != 'Direkomendasikan':
            continue
        new_score = calculate_score(p.scores, items)
        changes = {'criteria': {'before': before, 'after': items},
                   'score': {'before': p.score, 'after': new_score}}
        if new_score is None and p.decision == 'Direkomendasikan':
            changes['decision'] = {'before': p.decision, 'after': 'Belum dibahas'}
            p.decision = 'Belum dibahas'
            reset += 1
        p.score = new_score
        p.version += 1
        p.updated_at = now()
        db.add(p)
        db.add(Audit(proposal_id=p.id, actor=actor, action='Kriteria penilaian diperbarui',
            reason=body.reason.strip(), changes=changes))
        affected += 1
    pagu_rows = db.exec(select(RincianAnggaran).where(RincianAnggaran.tahun == year)
        .order_by(RincianAnggaran.id).with_for_update()).all()
    pagu_affected = 0
    for row in pagu_rows:
        scores = {c['key']: row.scores.get(c['key']) for c in items}
        new_score = calculate_score(scores, items)
        if row.criteria_version != current.version or row.score != new_score or row.scores != scores:
            row.scores = scores
            row.score = new_score
            row.criteria_version = current.version
            db.add(row)
            pagu_affected += 1
    db.commit()
    db.refresh(current)
    return {'config': current, 'affected': affected, 'reset_recommendations': reset,
        'pagu_affected': pagu_affected}
