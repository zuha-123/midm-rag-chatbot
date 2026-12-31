import hashlib
import secrets
import time
from collections import defaultdict, deque
from datetime import timedelta

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import Cookie, Depends, Header, HTTPException, Request

from . import config, db

hasher = PasswordHasher()
_DUMMY = hasher.hash("timing-equaliser")
_hits: dict[str, deque] = defaultdict(deque)


def get_db():
    with db.SessionLocal() as session:
        yield session


def rate_limit(key, limit, window=60):
    """In-memory sliding window: correct for one server process."""
    t = time.monotonic()
    if len(_hits) > 10_000:  # forget idle visitors so memory cannot grow without limit
        for old in [k for k, v in _hits.items() if not v or v[-1] < t - 600]:
            del _hits[old]
    q = _hits[key]
    while q and q[0] < t - window:
        q.popleft()
    if len(q) >= limit:
        raise HTTPException(429, "Too many requests. Please wait a minute.")
    q.append(t)


def client_ip(request: Request):
    return request.client.host if request.client else "?"


def token_hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


def check_password_rules(password):
    if len(password) < 12 or password.isdigit() or password.isalpha():
        raise ValueError("Password needs 12+ characters with more than only letters or only digits.")


def login(session, username, password):
    user = session.query(db.AdminUser).filter_by(username=username).first()
    if user and user.locked_until and user.locked_until > db.now():
        raise HTTPException(429, "Account temporarily locked. Try again later.")
    try:
        hasher.verify(user.password_hash if user else _DUMMY, password)
        valid = bool(user and user.active)
    except VerifyMismatchError:
        valid = False
    if not valid:
        if user:
            user.failed_logins += 1
            if user.failed_logins >= 5:  # progressive delay: 1, 2, 4 ... 60 minutes
                user.locked_until = db.now() + timedelta(minutes=min(60, 2 ** (user.failed_logins - 5)))
        session.add(db.AuditLog(user=username[:64], action="login_failed"))
        session.commit()
        raise HTTPException(401, "Invalid username or password")
    user.failed_logins, user.locked_until = 0, None
    token, csrf = secrets.token_urlsafe(32), secrets.token_urlsafe(24)
    session.query(db.AdminSession).filter(db.AdminSession.expires_at < db.now()).delete()
    session.add(db.AdminSession(token_hash=token_hash(token), user_id=user.id, csrf=csrf,
                                expires_at=db.now() + timedelta(hours=config.SESSION_HOURS)))
    session.add(db.AuditLog(user=user.username, action="login"))
    session.commit()
    return user, token, csrf


def require(permission):
    def dependency(request: Request, admin_session: str = Cookie(default="", alias="midm_admin_session"), x_csrf_token: str = Header(default=""),
                   session=Depends(get_db)):
        row = session.get(db.AdminSession, token_hash(admin_session)) if admin_session else None
        if not row or row.expires_at < db.now():
            raise HTTPException(401, "Sign in required")
        if request.method not in ("GET", "HEAD") and not secrets.compare_digest(x_csrf_token.encode(), row.csrf.encode()):
            raise HTTPException(403, "CSRF check failed")
        user = session.get(db.AdminUser, row.user_id)
        if not user or not user.active or permission not in session.get(db.Role, user.role).permissions:
            raise HTTPException(403, "Not permitted")
        user.csrf = row.csrf
        return user
    return dependency
