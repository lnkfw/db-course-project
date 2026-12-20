from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class AdBase(BaseModel):
    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid"
    )

    title: str = Field(min_length=1, max_length=150)
    description: str = Field(min_length=1)
    price: Decimal = Field(ge=0, max_digits=12, decimal_places=2)
    category_id: int = Field(gt=0)
    image_urls: list[str] = Field(default_factory=list, max_length=10)


class AdCreate(AdBase):
    pass


class AdUpdate(BaseModel):
    image_urls: list[str] | None = Field(default=None, max_length=10)
    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid"
    )

    title: str | None = Field(
        default=None,
        min_length=1,
        max_length=150
    )

    description: str | None = Field(
        default=None,
        min_length=1
    )

    price: Decimal | None = Field(
        default=None,
        ge=0,
        max_digits=12,
        decimal_places=2
    )

    category_id: int | None = Field(
        default=None,
        gt=0
    )


class AdResponse(AdBase):
    model_config = ConfigDict(from_attributes=True)

    ad_id: int
    seller_id: int
    status: Literal["active", "reserved", "hidden", "sold"]
    created_at: datetime
    updated_at: datetime


class AdVisibilityUpdate(BaseModel):
    model_config = ConfigDict(
        extra="forbid"
    )

    status: Literal["active", "hidden"]
