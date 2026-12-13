"""Visitor tokens and analysis rate limits."""
import hashlib
import os
import re
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, Request
from sqlalchemy import delete, func, or_, select

from app import db

HEADER = "X-Visitor-Token"
COOKIE = "visitor_token"
_TOKEN = re.compile(r"[A-Za-z0-9_-]{32,128}")


def read_token(request: Request) -> str | None:
    token = request.headers.get(HEADER) or request.cookies.get(COOKIE)
    return token if token and _TOKEN.fullmatch(token) else None


def client_ip(request: Request) -> str:
    """The caller's address, for rate limiting.

    Behind a proxy, CLIENT_IP_HEADER names a header that the proxy itself sets.
    X-Forwarded-For will not do: a client can put anything at the front of it.
    """
    header = os.getenv("CLIENT_IP_HEADER")
    if header and request.headers.get(header):
        return request.headers[header]
    return request.client.host if request.client else ""


def new_token() -> str:
    return secrets.token_urlsafe(32)


def digest(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def reserve_analysis(token: str, ip: str) -> None:
    """Count this attempt against the daily limits, or raise 429.

    A token is free to discard, so the same per-visitor limit also applies to the
    IP address. The row is committed before counting, so parallel requests cannot
    slip past the limit.
    """
    per_visitor = int(os.getenv("RATE_LIMIT_PER_VISITOR") or 5)
    total = int(os.getenv("RATE_LIMIT_DAILY_TOTAL") or 50)
    now = datetime.now(timezone.utc)
    usage = db.AnalysisUsage
    visitor_hash, ip_hash = digest(token), digest(ip)
    mine = or_(usage.visitor_hash == visitor_hash, usage.ip_hash == ip_hash)

    with db.session() as s:
        row = usage(day=now.date(), visitor_hash=visitor_hash, ip_hash=ip_hash)
        s.execute(delete(usage).where(usage.day < now.date()))
        s.add(row)
        s.commit()

        def used(*where):
            return s.scalar(
                select(func.count()).select_from(usage).where(usage.day == now.date(), *where)
            )

        if used(mine) > per_visitor:
            message = "You have reached your daily analysis limit."
        elif used() > total:
            message = "The daily analysis limit has been reached."
        else:
            return
        s.delete(row)
        s.commit()

    midnight = datetime.combine(now.date() + timedelta(days=1), datetime.min.time(), timezone.utc)
    retry = str(int((midnight - now).total_seconds()))
    raise HTTPException(429, message, headers={"Retry-After": retry})
