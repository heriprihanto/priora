"""Isolated browser-test server. Never uses the configured PostgreSQL database."""
import os
import tempfile

path = tempfile.TemporaryDirectory(prefix='priora-e2e-')
os.environ.update(
    DATABASE_URL='sqlite:///' + path.name + '/test.db',
    FIRST_SUPERUSER='reviewer@example.test',
    SECRET_KEY='test-only-secret-012345678901234567890123456789',
    GOOGLE_CLIENT_ID='test-google-client-id',
    GOOGLE_CLIENT_SECRET='test-google-client-secret',
    GOOGLE_REDIRECT_URI='http://127.0.0.1:5174/api/auth/google/callback',
    FRONTEND_URL='http://127.0.0.1:5174',
    TAHUN_ANGGARAN='2027',
)
from sqlmodel import SQLModel, Session
from app.db import engine
from app.auth import ensure_default_admin
from fixtures import seed_proposals
import app.main as main_mod
import uvicorn

main_mod.exchange_google_code = lambda code, redirect_uri: {
    'email': 'reviewer@example.test',
    'email_verified': True,
    'name': 'Reviewer E2E',
}

SQLModel.metadata.create_all(engine)
with Session(engine) as session:
    ensure_default_admin(session)
    seed_proposals(session)
uvicorn.run(main_mod.app, host='127.0.0.1', port=8001)
