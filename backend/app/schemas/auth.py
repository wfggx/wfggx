"""认证相关 DTO。"""
from __future__ import annotations  # 引入 __future__：提供本模块所需的基础能力

from pydantic import BaseModel, ConfigDict, Field  # 引入 pydantic：模型配置、请求/响应模型、字段约束


class LoginRequest(BaseModel):  # 定义类 LoginRequest：请求/响应模型
    username: str = Field(min_length=1, max_length=64)  # 设定 username: str：字段约束
    password: str = Field(min_length=1, max_length=128)  # 设定 password: str：字段约束


class UserData(BaseModel):  # 定义类 UserData：请求/响应模型
    model_config = ConfigDict(populate_by_name=True)  # 设定 model_config：模型配置
    id: int  # 处理id: int
    username: str # 字段 username，定义数据结构契约
    display_name: str = Field(alias="displayName") # 接口入参 display_name，由调用方按契约传入
    role: str  # 处理角色
    max_clearance: int = Field(alias="maxClearance")  # 设定 最高密级权限：别名、字段约束
    clearance_label: str = Field(alias="clearanceLabel", default="") # 接口入参 clearance_label，由调用方按契约传入


class LoginData(BaseModel):  # 定义类 LoginData：请求/响应模型
    access_token: str = Field(alias="accessToken") # 接口入参 access_token，由调用方按契约传入
    refresh_token: str = Field(alias="refreshToken") # 接口入参 refresh_token，由调用方按契约传入
    token_type: str = Field(alias="tokenType", default="Bearer")  # 设定 token_type: str：别名、字段约束
    expires_in: int = Field(alias="expiresIn")  # 设定 expires_in: int：别名、字段约束
    user: UserData # 字段 user，定义数据结构契约


class RefreshRequest(BaseModel):  # 定义类 RefreshRequest：请求/响应模型
    refresh_token: str = Field(alias="refreshToken") # 接口入参 refresh_token，由调用方按契约传入


class CreateUserRequest(BaseModel):  # 定义类 CreateUserRequest：请求/响应模型
    username: str = Field(min_length=1, max_length=64)  # 设定 username: str：字段约束
    display_name: str = Field(alias="displayName", min_length=1, max_length=128) # 接口入参 display_name，由调用方按契约传入
    password: str = Field(min_length=8, max_length=128)  # 设定 password: str：字段约束
    role: str  # 处理角色
    max_clearance: int = Field(alias="maxClearance", ge=0, le=3)  # 设定 最高密级权限：别名、字段约束
