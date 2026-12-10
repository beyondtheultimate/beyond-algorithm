import os,tempfile
_fd,_path=tempfile.mkstemp(prefix='beyond_algorithm_test_',suffix='.db')
os.close(_fd)
os.environ['DATABASE_URL']='sqlite:///'+_path.replace('\\','/')
os.environ['JWT_SECRET']='test-only-secret-never-used-outside-tests'
from app.db import Base,engine,SessionLocal
from app.seed import seed_labs
import pytest
from fastapi.testclient import TestClient
from app.main import app

@pytest.fixture(scope='session')
def client():
    Base.metadata.create_all(engine)
    with SessionLocal() as db: seed_labs(db)
    with TestClient(app,base_url='https://testserver') as c: yield c
    Base.metadata.drop_all(engine)
    try: os.remove(_path)
    except OSError: pass

@pytest.fixture
def account(client):
    import uuid
    def make(role='student'):
        suffix=uuid.uuid4().hex
        resp=client.post('/api/v1/auth/signup',json={'name':'Test User','email':f'{suffix}@example.com','password':'correct horse battery','role':role})
        assert resp.status_code==201,resp.text
        body=resp.json()
        return body,{'Authorization':f"Bearer {body['access_token']}"}
    return make
