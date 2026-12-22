import argparse
import json
from pathlib import Path
from sqlmodel import SQLModel, Session, select
from sqlalchemy import inspect, text
from .db import engine
from .auth import ensure_default_admin
from . import models

parser = argparse.ArgumentParser(description='Inisialisasi database PRIORA')
parser.add_argument('command', choices=['init-db', 'seed-pagu'])
args = parser.parse_args()
SQLModel.metadata.create_all(engine)
with engine.begin() as connection:
    existing_tables = set(inspect(connection).get_table_names())
    additions = {
        'opd': {
            'nama_opd': "VARCHAR(250) NOT NULL DEFAULT ''",
            'kode_opd': "VARCHAR(100) NOT NULL DEFAULT ''",
        },
        'kategori_belanja': {'kelompok': "VARCHAR(150) NOT NULL DEFAULT 'LAIN - LAIN'"},
        'rincian_anggaran': {
            'uraian_belanja': "VARCHAR(1000) NOT NULL DEFAULT ''",
            'tags': "VARCHAR(1000) NOT NULL DEFAULT ''",
            'scores': "JSON NOT NULL DEFAULT '{}'",
            'score': "FLOAT",
            'criteria_version': "INTEGER NOT NULL DEFAULT 1",
        },
        'priora_proposals': {
            'validation_status': "VARCHAR(64) NOT NULL DEFAULT 'Belum divalidasi'",
            'validation_notes': "TEXT NOT NULL DEFAULT ''",
        },
    }
    for table, columns in additions.items():
        if table not in existing_tables: continue
        existing_columns = {column['name'] for column in inspect(connection).get_columns(table)}
        for column, definition in columns.items():
            if column not in existing_columns:
                connection.execute(text(f'ALTER TABLE "{table}" ADD COLUMN "{column}" {definition}'))
        if table == 'opd':
            if 'nama' in existing_columns and 'nama_opd' not in existing_columns:
                connection.execute(text('UPDATE "opd" SET "nama_opd" = "nama"'))
            if 'kode' in existing_columns and 'kode_opd' not in existing_columns:
                connection.execute(text('UPDATE "opd" SET "kode_opd" = "kode"'))
if args.command == 'seed-pagu':
    with Session(engine) as session:
        ensure_default_admin(session)
        has_opds = session.exec(select(models.OPD)).first()
        has_categories = session.exec(select(models.KategoriBelanja)).first()
        has_details = session.exec(select(models.RincianAnggaran)).first()
        if has_opds or has_categories or has_details:
            print('Seed Pagu OPD dilewati: tabel sudah berisi data.')
        else:
            data = json.loads(Path(__file__).with_name('pagu_seed.json').read_text())
            opds = [models.OPD(nama_opd=item['name'], kode_opd=item['code']) for item in data['opds']]
            categories = [models.KategoriBelanja(kategori=item['name'], kelompok=item['group']) for item in data['categories']]
            session.add_all(opds + categories); session.flush()
            details = []
            for opd, item in zip(opds, data['opds']):
                for category, value in zip(categories, item['values']):
                    if value:
                        details.append(models.RincianAnggaran(opd_id=opd.id, kategori_belanja_id=category.id,
                            uraian=category.kategori, nilai=value, tahun=2027))
            session.add_all(details); session.commit()
            print(f"Seed Pagu OPD siap: {len(opds)} OPD, {len(categories)} jenis alokasi, {len(details)} nilai terisi.")
else:
    with Session(engine) as session:
        ensure_default_admin(session)
    print('Tabel PRIORA siap.')
