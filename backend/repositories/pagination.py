from sqlalchemy import func, select


def fetch_page(db, query, paging):
    if paging is None:
        rows = db.execute(query).mappings().all()
        return rows, len(rows)
    page, limit = paging
    total = db.scalar(select(func.count()).select_from(query.order_by(None).subquery()))
    rows = db.execute(query.offset((page - 1) * limit).limit(limit)).mappings().all()
    return rows, total
