from fastapi import APIRouter, HTTPException, Path, Query

from ...repositories import reports
from ..schemas.report import CategoryReport, FunnelReport, PriceEvent, SellerReport

router = APIRouter(prefix="/reports", tags=["Отчёты"])


@router.get("/categories", summary="Активные объявления и цены по категориям")
def categories() -> list[CategoryReport]:
    return reports.categories()


@router.get("/sellers", summary="Рейтинг продавцов по завершённым сделкам и оценкам покупателей")
def sellers(page: int = Query(1, ge=1, le=10**9),
            limit: int = Query(20, ge=1, le=100)) -> list[SellerReport]:
    return reports.sellers(page, limit)


@router.get("/funnel", summary="Воронка по всей площадке")
def funnel() -> FunnelReport:
    """Число записей на каждом этапе. У объявления может быть несколько чатов и сделок."""
    return reports.funnel()


@router.get("/price-history/{ad_id}", summary="Начальная цена и изменения цены объявления")
def price_history(ad_id: int = Path(gt=0, le=2**63 - 1)) -> list[PriceEvent]:
    events = reports.price_history(ad_id)
    if events is None:
        raise HTTPException(404, "Объявление не найдено")
    return events
