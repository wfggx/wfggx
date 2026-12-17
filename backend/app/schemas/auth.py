"""认证相关 DTO。"""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=128)


class UserData(BaseModel):
    model_config = ConfigDict(populate_by_name=True)
    id: int
    username: str
    display_name: str = Field(alias="displayName")
    role: str
    max_clearance: int = Field(alias="maxClearance")
    clearance_label: str = Field(alias="clearanceLabel", default="")


class LoginData(BaseModel):
    access_token: str = Field(alias="accessToken")
    refresh_token: str = Field(alias="refreshToken")
    token_type: str = Field(alias="tokenType", default="Bearer")
    expires_in: int = Field(alias="expiresIn")
    user: UserData


class RefreshRequest(BaseModel):
    refresh_token: str = Field(alias="refreshToken")


class CreateUserRequest(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    display_name: str = Field(alias="displayName", min_length=1, max_length=128)
    password: str = Field(min_length=8, max_length=128)
    role: str
    max_clearance: int = Field(alias="maxClearance", ge=0, le=3)
