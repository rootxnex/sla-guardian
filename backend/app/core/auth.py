"""Small, replaceable bearer-token auth adapter for the demo runtime.

Use AUTH_REQUIRED=true outside local compatibility mode. Replace the in-memory
demo account store with Supabase Auth or an identity provider for production.
"""
from __future__ import annotations

import secrets
from dataclasses import dataclass

from fastapi import HTTPException, Security
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .config import settings

bearer = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class Actor:
    username: str
    role: str
    customer_id: str | None = None


DEMO_ACCOUNTS = {
    "customer@demo.local": ("customer-demo", Actor("customer@demo.local", "customer", "CUST-100")),
    "operator@demo.local": ("operator-demo", Actor("operator@demo.local", "operator")),
    "admin@demo.local": ("admin-demo", Actor("admin@demo.local", "admin")),
}
_sessions: dict[str, Actor] = {}


def login(username: str, password: str) -> tuple[str, Actor] | None:
    account = DEMO_ACCOUNTS.get(username.casefold())
    if not account or not secrets.compare_digest(account[0], password):
        return None
    token = secrets.token_urlsafe(32)
    _sessions[token] = account[1]
    return token, account[1]


def current_actor(credentials: HTTPAuthorizationCredentials | None = Security(bearer)) -> Actor | None:
    if not credentials:
        if settings.auth_required:
            raise HTTPException(401, "Authentication required")
        return None
    actor = _sessions.get(credentials.credentials)
    if not actor:
        raise HTTPException(401, "Invalid or expired session")
    return actor


def require_roles(*roles: str):
    def dependency(actor: Actor | None = Security(current_actor)) -> Actor | None:
        if actor is None:
            return None
        if actor.role not in roles:
            raise HTTPException(403, "You do not have permission for this action")
        return actor
    return dependency
