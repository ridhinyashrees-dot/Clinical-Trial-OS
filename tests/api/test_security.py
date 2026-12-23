import pytest
from api.security import hash_password, read_token, sign_token, verify_password

def test_password_hash_and_token_roundtrip():
    hashed=hash_password('synthetic-test-password')
    assert verify_password('synthetic-test-password',hashed)
    assert not verify_password('wrong-password',hashed)
    assert read_token(sign_token('USR-1','patient'))==('USR-1','patient')

def test_token_signature_is_checked():
    token=sign_token('USR-1','patient')
    replacement='0' if token[-1]!='0' else '1'
    with pytest.raises(ValueError): read_token(token[:-1]+replacement)

def test_password_minimum_is_enforced():
    with pytest.raises(ValueError): hash_password('short')
