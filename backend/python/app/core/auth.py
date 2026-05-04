"""
JWT认证模块
提供用户认证、Token生成与验证功能
"""

import time
import logging
import hashlib
import secrets
from typing import Optional, Dict, Any
from jose import jwt, JWTError
from fastapi import HTTPException, Security, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

from app.core.config import settings

logger = logging.getLogger("networkops.auth")

security = HTTPBearer(auto_error=False)

_users_db: Dict[str, Dict[str, Any]] = {}


def _hash_password(password: str, salt: str = None) -> str:
    """使用PBKDF2哈希密码"""
    if salt is None:
        salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 100000)
    return f"{salt}${dk.hex()}"


def _init_default_user():
    """初始化默认管理员用户"""
    if settings.DEFAULT_ADMIN_USER and settings.DEFAULT_ADMIN_PASSWORD:
        _users_db[settings.DEFAULT_ADMIN_USER] = {
            "username": settings.DEFAULT_ADMIN_USER,
            "hashed_password": _hash_password(settings.DEFAULT_ADMIN_PASSWORD),
            "role": "admin"
        }


_init_default_user()


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """验证密码"""
    salt = hashed_password.split("$")[0]
    return _hash_password(plain_password, salt) == hashed_password


def create_access_token(data: Dict[str, Any]) -> str:
    """创建JWT Token"""
    to_encode = data.copy()
    expire = time.time() + settings.JWT_TOKEN_EXPIRE_HOURS * 3600
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def decode_token(token: str) -> Optional[Dict[str, Any]]:
    """解码JWT Token"""
    try:
        payload = jwt.decode(token, settings.JWT_SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
        if payload.get("exp", 0) < time.time():
            return None
        return payload
    except JWTError:
        return None


def authenticate_user(username: str, password: str) -> Optional[Dict[str, Any]]:
    """认证用户"""
    user = _users_db.get(username)
    if not user:
        return None
    if not verify_password(password, user["hashed_password"]):
        return None
    return {"username": user["username"], "role": user["role"]}


async def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Security(security)
) -> Optional[Dict[str, Any]]:
    """获取当前认证用户（可选，不强制）"""
    if not credentials:
        return None

    payload = decode_token(credentials.credentials)
    if not payload:
        return None

    return {"username": payload.get("sub"), "role": payload.get("role", "user")}


async def require_auth(
    credentials: Optional[HTTPAuthorizationCredentials] = Security(security)
) -> Dict[str, Any]:
    """强制要求认证"""
    if not credentials:
        raise HTTPException(status_code=401, detail="未提供认证凭据")

    payload = decode_token(credentials.credentials)
    if not payload:
        raise HTTPException(status_code=401, detail="Token无效或已过期")

    return {"username": payload.get("sub"), "role": payload.get("role", "user")}
