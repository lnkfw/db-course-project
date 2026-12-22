from fastapi import APIRouter

from ..schemas.category import CategoryResponse
from ...repositories.accounts import active_categories

router = APIRouter(prefix="/categories", tags=["Категории"])


@router.get("")
def get_categories() -> list[CategoryResponse]:
    return active_categories()
