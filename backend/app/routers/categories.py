from fastapi import APIRouter

from ..schemas.category import CategoryResponse
from ..storage import categories, use_postgres

router = APIRouter(prefix="/categories", tags=["Категории"])


@router.get("")
def get_categories() -> list[CategoryResponse]:
    if use_postgres:
        from ...repositories.accounts import active_categories
        return active_categories()
    return [category for category in categories.values() if category.is_active]
