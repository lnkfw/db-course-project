from datetime import datetime

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    SecretStr
)


class UserRegister(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr = Field(max_length=255)

    password: SecretStr = Field(
        min_length=8,
        max_length=128
    )

    display_name: str = Field(
        min_length=1,
        max_length=100,
        pattern=r"\S"
    )


class UserLogin(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr = Field(max_length=255)

    password: SecretStr = Field(
        min_length=1,
        max_length=128
    )


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    user_id: int

    email: EmailStr

    is_active: bool

    created_at: datetime


class ProfileResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    user_id: int

    display_name: str

    phone: str | None = None

    city: str | None = None

    avatar_url: str | None = None

    updated_at: datetime


class ProfileUpdate(BaseModel):
    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid"
    )

    display_name: str | None = Field(
        default=None,
        min_length=1,
        max_length=100
    )

    phone: str | None = Field(
        default=None,
        max_length=20
    )

    city: str | None = Field(
        default=None,
        max_length=100
    )

    avatar_url: str | None = None


class TokenResponse(BaseModel):
    access_token: str

    token_type: str = "bearer"