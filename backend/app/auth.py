"""Password hashing and bearer-token sessions (standard library only)."""
import hashlib
import hmac
import secrets
import time

from fastapi import Header, HTTPException

from . import db

SESSION_SECONDS = 7 * 24 * 3600


def hash_password(password: str, salt: bytes = None) -> str:
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)
    return f"{salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    salt = stored.split("$")[0]
    return hmac.compare_digest(hash_password(password, bytes.fromhex(salt)), stored)


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def create_session(conn, user_id: int) -> str:
    token = secrets.token_urlsafe(32)
    conn.execute("INSERT INTO sessions VALUES (?,?,?)",
                 (_token_hash(token), user_id, int(time.time()) + SESSION_SECONDS))
    return token


def current_user(authorization: str = Header(default=None)) -> dict:
    token = (authorization or "").removeprefix("Bearer ").strip()
    with db.connect() as conn:
        row = conn.execute(
            "SELECT u.* FROM sessions s JOIN users u ON u.id = s.user_id "
            "WHERE s.token_hash = ? AND s.expires_at > ?",
            (_token_hash(token), int(time.time()))).fetchone()
    if not row:
        raise HTTPException(401, "Please sign in")
    return db.row_dict(row)
