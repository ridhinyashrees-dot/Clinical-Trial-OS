from datetime import datetime, timedelta, timezone
import hashlib, hmac, os, secrets

def hash_password(password: str, salt: bytes | None = None) -> str:
    if len(password) < 10: raise ValueError('Password must contain at least 10 characters.')
    salt = salt or secrets.token_bytes(16)
    return salt.hex() + ':' + hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1).hex()

def verify_password(password: str, encoded: str) -> bool:
    try:
        salt_hex, expected = encoded.split(':', 1)
        return hmac.compare_digest(hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt_hex), n=2**14, r=8, p=1).hex(), expected)
    except (ValueError, TypeError): return False

def sign_token(subject: str, role: str, secret: str | None = None) -> str:
    secret = secret or os.getenv('APP_SECRET_KEY', 'local-development-only-change-me')
    payload = f'{subject}|{role}|{int((datetime.now(timezone.utc)+timedelta(hours=12)).timestamp())}'
    signature = hmac.new(secret.encode(), payload.encode(), hashlib.sha256).hexdigest()
    return payload.encode().hex()+'.'+signature

def read_token(token: str, secret: str | None = None) -> tuple[str, str]:
    secret = secret or os.getenv('APP_SECRET_KEY', 'local-development-only-change-me')
    try:
        raw, signature = token.split('.', 1); payload = bytes.fromhex(raw).decode()
        if not hmac.compare_digest(signature, hmac.new(secret.encode(), payload.encode(), hashlib.sha256).hexdigest()): raise ValueError()
        subject, role, expiry = payload.split('|')
        if int(expiry) < int(datetime.now(timezone.utc).timestamp()): raise ValueError()
        return subject, role
    except Exception as exc: raise ValueError('Invalid or expired session.') from exc
