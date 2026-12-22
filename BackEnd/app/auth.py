import base64
import hashlib
import hmac
import json
import secrets
import time
import httpx
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import func
from sqlmodel import Session, select
from . import config
from .db import get_session
from .models import User, now

bearer = HTTPBearer(auto_error=False)

ROLE_LABELS = {
    'admin': 'Administrator',
    'bidang': 'User Bidang',
    'kelurahan': 'User Kelurahan',
    'kecamatan': 'User Kecamatan',
}

def _sign(data: str) -> str:
    return hmac.new(config.SECRET.encode(), data.encode(), hashlib.sha256).hexdigest()

def issue_token(user: User) -> str:
    payload = {
        'sub': user.email.lower(),
        'role': user.role,
        'name': user.name or user.email,
        'exp': int(time.time()) + 28800,
        'nonce': secrets.token_hex(16),
    }
    data = base64.urlsafe_b64encode(json.dumps(payload).encode()).decode()
    return data + '.' + _sign(data)

def issue_oauth_state() -> str:
    payload = {'exp': int(time.time()) + 600, 'nonce': secrets.token_hex(16)}
    data = base64.urlsafe_b64encode(json.dumps(payload).encode()).decode()
    return data + '.' + _sign(data)

def verify_oauth_state(state: str) -> bool:
    try:
        if not config.SECRET or not state:
            return False
        data, signature = state.split('.')
        if not hmac.compare_digest(signature, _sign(data)):
            return False
        payload = json.loads(base64.urlsafe_b64decode(data))
        return payload['exp'] > time.time()
    except (ValueError, KeyError, TypeError):
        return False

def exchange_google_code(code: str, redirect_uri: str) -> dict:
    """Exchange Google OAuth authorization code for verified user profile."""
    with httpx.Client(timeout=15.0) as client:
        token_resp = client.post(
            'https://oauth2.googleapis.com/token',
            data={
                'code': code,
                'client_id': config.GOOGLE_CLIENT_ID,
                'client_secret': config.GOOGLE_CLIENT_SECRET,
                'redirect_uri': redirect_uri,
                'grant_type': 'authorization_code',
            },
        )
        if token_resp.status_code != 200:
            raise HTTPException(401, 'Gagal memverifikasi kode otorisasi Google.')
        access_token = token_resp.json().get('access_token')
        if not access_token:
            raise HTTPException(401, 'Token akses Google tidak ditemukan.')
        info_resp = client.get(
            'https://openidconnect.googleapis.com/v1/userinfo',
            headers={'Authorization': f'Bearer {access_token}'},
        )
        if info_resp.status_code != 200:
            raise HTTPException(401, 'Gagal mengambil profil akun Google.')
        return info_resp.json()

def ensure_default_admin(db: Session) -> None:
    """Ensure FIRST_SUPERUSER is registered as an active admin in priora_users."""
    if not config.ADMIN:
        return
    email = config.ADMIN.strip().lower()
    existing = db.exec(select(User).where(func.lower(User.email) == email)).first()
    if not existing:
        db.add(User(email=email, name='Administrator', role='admin', is_active=True))
        db.commit()

def current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_session),
) -> User:
    try:
        if not config.SECRET or not credentials:
            raise ValueError()
        data, signature = credentials.credentials.split('.')
        if not hmac.compare_digest(signature, _sign(data)):
            raise ValueError()
        payload = json.loads(base64.urlsafe_b64decode(data))
        if payload['exp'] <= time.time() or not payload.get('sub'):
            raise ValueError()
        email = payload['sub'].strip().lower()
    except (ValueError, KeyError, TypeError):
        raise HTTPException(401, 'Sesi berakhir. Silakan masuk kembali.')
    user = db.exec(select(User).where(func.lower(User.email) == email)).first()
    if not user or not user.is_active:
        raise HTTPException(401, 'Akun tidak terdaftar atau dinonaktifkan. Silakan masuk kembali.')
    return user

def require_roles(*roles: str):
    """Dependency factory that restricts access to users with one of the allowed roles."""
    def _checker(user: User = Depends(current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(403, 'Anda tidak memiliki hak akses untuk tindakan ini.')
        return user
    return _checker

require_admin = require_roles('admin')
