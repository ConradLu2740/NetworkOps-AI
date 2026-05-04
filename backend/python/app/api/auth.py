"""
认证API模块
提供用户登录、用户信息查询接口
"""

from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel

from app.core.auth import authenticate_user, create_access_token, get_current_user

router = APIRouter()


class LoginRequest(BaseModel):
    username: str
    password: str


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    username: str
    role: str


class UserInfo(BaseModel):
    username: str
    role: str


@router.post("/auth/login", response_model=LoginResponse)
async def login(req: LoginRequest):
    """用户登录，返回JWT Token"""
    user = authenticate_user(req.username, req.password)
    if not user:
        raise HTTPException(status_code=401, detail="用户名或密码错误")

    token = create_access_token({"sub": user["username"], "role": user["role"]})
    return LoginResponse(
        access_token=token,
        username=user["username"],
        role=user["role"]
    )


@router.get("/auth/me", response_model=UserInfo)
async def get_me(user=Depends(get_current_user)):
    """获取当前用户信息"""
    if not user:
        raise HTTPException(status_code=401, detail="未认证")
    return UserInfo(username=user["username"], role=user["role"])
