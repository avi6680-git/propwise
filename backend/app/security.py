from __future__ import annotations

import os
import secrets

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBasic, HTTPBasicCredentials


basic_auth = HTTPBasic(auto_error=False)


def require_admin_auth(credentials: HTTPBasicCredentials | None = Depends(basic_auth)) -> None:
    username = os.getenv("ADMIN_USERNAME")
    password = os.getenv("ADMIN_PASSWORD")
    if not username or not password:
        return
    if credentials is None:
        raise_admin_auth()
    username_ok = secrets.compare_digest(credentials.username, username)
    password_ok = secrets.compare_digest(credentials.password, password)
    if not (username_ok and password_ok):
        raise_admin_auth()


def raise_admin_auth() -> None:
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Admin authentication required",
        headers={"WWW-Authenticate": 'Basic realm="PropWise Admin"'},
    )
