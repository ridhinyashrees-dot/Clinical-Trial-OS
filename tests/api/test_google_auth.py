from fastapi.testclient import TestClient

from api import main
from api.security import hash_password, read_token


class MemoryStore:
    def __init__(self, users=None):
        self.users = {user['email']: dict(user) for user in (users or [])}
        self.patients = {}
        self.counter = 0

    def get(self, collection, key, value):
        records = self.users.values() if collection == 'users' else self.patients.values()
        return next((dict(item) for item in records if item.get(key) == value), None)

    def insert(self, collection, record):
        target = self.users if collection == 'users' else self.patients
        key = record['email'] if collection == 'users' else record['patient_id']
        if key in target:
            raise ValueError('Record already exists.')
        target[key] = dict(record)

    def new_id(self, prefix):
        self.counter += 1
        return f'{prefix}-{self.counter}'

    @staticmethod
    def now():
        return '2026-01-01T00:00:00+00:00'


def setup_google(monkeypatch, store, claims):
    monkeypatch.setenv('GOOGLE_CLIENT_ID', 'test-client-id')
    monkeypatch.setattr(main, 'store_factory', lambda: store)
    monkeypatch.setattr('google.oauth2.id_token.verify_oauth2_token', lambda credential, request, audience: claims(credential, audience) if callable(claims) else claims)
    return TestClient(main.app)


def test_email_password_login_is_unchanged(monkeypatch):
    user = {'user_id': 'USR-1', 'email': 'patient@example.com', 'role': 'patient', 'password_hash': hash_password('synthetic-password')}
    client = setup_google(monkeypatch, MemoryStore([user]), {'sub': 'google-1', 'email': user['email'], 'email_verified': True, 'name': 'Patient Example'})
    response = client.post('/auth/login', json={'email': user['email'], 'password': 'synthetic-password', 'role': 'patient'})
    assert response.status_code == 200
    assert read_token(response.json()['access_token']) == ('USR-1', 'patient')


def test_manual_patient_registration_is_unchanged(monkeypatch):
    store = MemoryStore()
    client = setup_google(monkeypatch, store, {'sub': 'unused', 'email': 'unused@example.com', 'email_verified': True})
    response = client.post('/auth/register/patient', json={
        'full_name': 'Manual Patient',
        'email': 'manual@example.com',
        'password': 'synthetic-password',
        'age': 29,
        'gender': 'Prefer not to say',
        'phone': '+1 555 0101'
    })
    assert response.status_code == 201
    assert response.json()['patient_id']
    assert store.users['manual@example.com']['role'] == 'patient'
    assert store.patients[response.json()['patient_id']]['age'] == 29


def test_google_sign_in_reuses_existing_patient(monkeypatch):
    user = {'user_id': 'USR-2', 'email': 'patient@example.com', 'role': 'patient'}
    client = setup_google(monkeypatch, MemoryStore([user]), {'sub': 'google-2', 'email': user['email'], 'email_verified': True})
    response = client.post('/auth/google', json={'credential': 'valid-google-id-token'})
    assert response.status_code == 200
    assert response.json()['user_id'] == 'USR-2'
    assert read_token(response.json()['access_token']) == ('USR-2', 'patient')


def test_google_id_token_verification_uses_configured_client_id(monkeypatch):
    seen = {}
    claims = {
        'sub': 'google-audience-check',
        'email': 'patient@example.com',
        'email_verified': True,
    }

    def verify(_credential, audience):
        seen['audience'] = audience
        return claims

    client = setup_google(monkeypatch, MemoryStore(), verify)
    response = client.post('/auth/google', json={'credential': 'valid-google-id-token'})
    assert response.status_code == 200
    assert seen['audience'] == 'test-client-id'


def test_google_first_login_collects_and_creates_patient_profile(monkeypatch):
    store = MemoryStore()
    client = setup_google(monkeypatch, store, {'sub': 'google-3', 'email': 'new@example.test', 'email_verified': True, 'name': 'New Patient'})
    first = client.post('/auth/google', json={'credential': 'valid-google-id-token'})
    assert first.status_code == 200
    assert first.json()['needs_profile'] is True
    assert store.users == {}
    created = client.post('/auth/google', json={'credential': 'valid-google-id-token', 'full_name': 'New Patient', 'age': 35, 'gender': 'Prefer not to say', 'phone': '+1 555 0100'})
    assert created.status_code == 200
    assert created.json()['role'] == 'patient'
    assert len(store.users) == 1
    assert len(store.patients) == 1
    assert next(iter(store.patients.values()))['age'] == 35


def test_google_cannot_authorize_admin_accounts(monkeypatch):
    user = {'user_id': 'USR-4', 'email': 'admin@example.com', 'role': 'admin', 'authorization_status': 'pending'}
    client = setup_google(monkeypatch, MemoryStore([user]), {'sub': 'google-4', 'email': user['email'], 'email_verified': True})
    response = client.post('/auth/google', json={'credential': 'valid-google-id-token', 'role': 'admin'})
    assert response.status_code == 403
    assert 'not authorized' in response.json()['detail'].lower()


def test_google_cannot_create_unregistered_administrator(monkeypatch):
    store = MemoryStore()
    client = setup_google(monkeypatch, store, {'sub': 'google-new-admin', 'email': 'new-admin@example.test', 'email_verified': True, 'name': 'New Admin'})
    response = client.post('/auth/google', json={'credential': 'valid-google-id-token', 'role': 'admin'})
    assert response.status_code == 403
    assert 'no registered administrator' in response.json()['detail'].lower()
    assert store.users == {}


def test_google_admin_role_mismatch_even_when_authorized(monkeypatch):
    user = {'user_id': 'USR-5', 'email': 'admin@example.test', 'role': 'admin', 'authorization_status': 'authorized'}
    client = setup_google(monkeypatch, MemoryStore([user]), {'sub': 'google-5', 'email': user['email'], 'email_verified': True})
    response = client.post('/auth/google', json={'credential': 'valid-google-id-token', 'role': 'admin'})
    assert response.status_code == 403
    assert 'email and password' in response.json()['detail'].lower()


def test_invalid_google_token_is_rejected(monkeypatch):
    def invalid(_credential, _audience):
        raise ValueError('bad token')

    client = setup_google(monkeypatch, MemoryStore(), invalid)
    response = client.post('/auth/google', json={'credential': 'invalid-google-id-token'})
    assert response.status_code == 401
    assert 'invalid google credentials' in response.json()['detail'].lower()
