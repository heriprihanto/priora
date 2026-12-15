"""Isolated browser-test server. Never uses the configured PostgreSQL database."""
import os
import tempfile

path = tempfile.TemporaryDirectory(prefix='priora-e2e-')
os.environ.update(DATABASE_URL='sqlite:///'+path.name+'/test.db', FIRST_SUPERUSER='reviewer@example.test',
    FIRST_SUPERUSER_PASSWORD='test-only-password', SECRET_KEY='test-only-secret-012345678901234567890123456789', TAHUN_ANGGARAN='2027')
from sqlmodel import SQLModel, Session
from app.db import engine
from fixtures import seed_proposals
from app.main import app
import uvicorn
SQLModel.metadata.create_all(engine)
with Session(engine) as session:
    seed_proposals(session)
uvicorn.run(app,host='127.0.0.1',port=8001)
