from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class CategoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True, str_strip_whitespace=True)

    category_id: int = Field(gt=0)
    name: str = Field(min_length=1, max_length=100)
    description: str | None = None
    is_active: bool = True
    created_at: datetime
