"""Synthetic proposals for isolated tests; no external data file required."""
from app.models import Proposal

def seed_proposals(session):
    records = [
        ('2981451', 'Fisik', 'Pemeliharaan Jalan', 'Jalan uji rusak', 'Lokasi A', 'Tegal Selatan', 'Kelurahan Uji A', 'OPD Teknis'),
        ('3099184', 'Fisik', 'Saluran', 'Saluran uji rusak', 'Lokasi B', 'Tegal Barat', 'Kelurahan Uji B', ''),
        ('3107784', 'Fisik', 'Saluran', 'Saluran uji rusak', 'Lokasi B', 'Tegal Barat', 'Kelurahan Uji B', 'OPD Teknis'),
        ('3075775', 'Non Fisik', 'Pelatihan', 'Kebutuhan pelatihan uji', 'Lokasi C', 'Tegal Selatan', 'Kelurahan Uji A', 'OPD Pelatihan'),
        ('TEST-HIBAH', 'Hibah', 'Bantuan', 'Kebutuhan bantuan uji', 'Lokasi D', 'Tegal Barat', 'Kelurahan Uji B', ''),
    ]
    for source_id, category, dictionary, description, address, district, village, opd in records:
        session.add(Proposal(source_id=source_id, year=2027, submitted_date='01-01-2026',
            proposer='Pengusul Uji', category=category, dictionary=dictionary, description=description,
            address=address, district=district, village=village, opd=opd))
    session.commit()
