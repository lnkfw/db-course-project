from pydantic import Field

from .common import Input


class ReviewInput(Input):
    rating: int = Field(ge=1, le=5, strict=True)
    comment: str | None = None
