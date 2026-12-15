import os
from pathlib import Path
from dotenv import load_dotenv
from sqlalchemy.engine import URL

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / 'BackEnd' / '.env')
YEAR = int(os.getenv('TAHUN_ANGGARAN', '2027'))
ADMIN = os.getenv('FIRST_SUPERUSER', '')
PASSWORD = os.getenv('FIRST_SUPERUSER_PASSWORD', '')
SECRET = os.getenv('SECRET_KEY', '')

def database_url():
    override = os.getenv('DATABASE_URL')
    if override:
        if override.startswith('postgresql://'):
            override = override.replace('postgresql://', 'postgresql+psycopg://', 1)
        return override
    return URL.create('postgresql+psycopg', username=os.getenv('POSTGRES_USER'),
        password=os.getenv('POSTGRES_PASSWORD'), host=os.getenv('POSTGRES_SERVER', 'localhost'),
        port=int(os.getenv('POSTGRES_PORT', '5432')), database=os.getenv('POSTGRES_DB', 'priora'))
