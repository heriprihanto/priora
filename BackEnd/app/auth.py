import base64
import hashlib
import hmac
import json
import secrets
import time
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from . import config

bearer = HTTPBearer(auto_error=False)

def issue_token():
    data = base64.urlsafe_b64encode(json.dumps({'sub': config.ADMIN, 'exp': int(time.time()) + 28800,
        'nonce': secrets.token_hex(16)}).encode()).decode()
    signature = hmac.new(config.SECRET.encode(), data.encode(), hashlib.sha256).hexdigest()
    return data + '.' + signature

def current_user(credentials: HTTPAuthorizationCredentials | None = Depends(bearer)):
    try:
        if not config.SECRET or not credentials:
            raise ValueError()
        data, signature = credentials.credentials.split('.')
        expected = hmac.new(config.SECRET.encode(), data.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(signature, expected):
            raise ValueError()
        payload = json.loads(base64.urlsafe_b64decode(data))
        if payload['exp'] <= time.time() or payload['sub'] != config.ADMIN:
            raise ValueError()
        return payload['sub']
    except (ValueError, KeyError, TypeError):
        raise HTTPException(401, 'Sesi berakhir. Silakan masuk kembali.')


def require_admin(user: str = Depends(current_user)):
    if user != config.ADMIN:
        raise HTTPException(403, 'Hanya admin yang dapat mengubah kriteria.')
    return user
