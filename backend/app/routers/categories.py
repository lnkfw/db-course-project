from fastapi import APIRouter

from ..schemas.category import CategoryResponse
from ..storage import categories

router = APIRouter(prefix="/categories", tags=["Категории"])


@router.get("")
async def get_categories() -> list[CategoryResponse]:
    return [category for category in categories.values() if category.is_active]
