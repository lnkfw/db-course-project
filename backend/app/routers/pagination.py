from fastapi import Query


def pagination(
    page: int | None = Query(None, ge=1, le=10**9, description="Номер страницы, начиная с 1"),
    limit: int | None = Query(None, ge=1, le=100, description="Размер страницы, по умолчанию 20"),
):
    # Старые клиенты запрашивают весь список без параметров.
    if page is None and limit is None:
        return None
    return page or 1, limit or 20
