from sqlmodel import create_engine, Session
from .config import database_url

url = database_url()
engine = create_engine(url, pool_pre_ping=True, connect_args=(
    {'check_same_thread': False} if str(url).startswith('sqlite') else {'connect_timeout': 5}))

def get_session():
    with Session(engine) as session:
        yield session
