"""Read-only reports based on sql/analytics_pack, compatible with revision 0002."""
from sqlalchemy import text

from ..app.core.database import SessionLocal
from ..app.models import Ad


def categories():
    with SessionLocal() as db:
        return db.execute(text("""
            SELECT c.category_id, c.name AS category_name,
                   count(a.ad_id) AS active_ads_count,
                   round(avg(a.price), 2) AS average_asking_price,
                   min(a.price) AS min_price, max(a.price) AS max_price
            FROM categories c
            LEFT JOIN ads a ON a.category_id = c.category_id AND a.status = 'active'
            GROUP BY c.category_id, c.name
            ORDER BY active_ads_count DESC, c.name, c.category_id
        """)).mappings().all()


def sellers(page, limit):
    # Only reviews submitted by buyers contribute to a seller's rating.
    with SessionLocal() as db:
        return db.execute(text("""
            WITH stats AS (
                SELECT a.seller_id, count(d.deal_id) AS completed_deals,
                       avg(r.rating) AS rating, count(r.review_id) AS review_count
                FROM ads a
                LEFT JOIN deals d ON d.ad_id = a.ad_id AND d.status = 'completed'
                LEFT JOIN reviews r ON r.deal_id = d.deal_id AND r.author_id = d.buyer_id
                GROUP BY a.seller_id
            )
            SELECT rank() OVER (ORDER BY completed_deals DESC, rating DESC NULLS LAST)
                       AS seller_rank,
                   seller_id, completed_deals, round(rating, 2) AS average_rating, review_count
            FROM stats
            ORDER BY seller_rank, seller_id
            LIMIT :limit OFFSET :offset
        """), {"limit": limit, "offset": (page - 1) * limit}).mappings().all()


def funnel():
    with SessionLocal() as db:
        return db.execute(text("""
            SELECT (SELECT count(*) FROM ads) AS ads_count,
                   (SELECT count(*) FROM chats) AS chats_count,
                   count(*) AS deals_count,
                   count(*) FILTER (WHERE status = 'completed') AS completed_count,
                   (SELECT count(*) FROM reviews) AS reviews_count
            FROM deals
        """)).mappings().one()


def price_history(ad_id):
    with SessionLocal() as db:
        if db.get(Ad, ad_id) is None:
            return None
        return db.execute(text("""
            SELECT changed_at, CAST(old_data ->> 'price' AS numeric) AS old_price,
                   CAST(new_data ->> 'price' AS numeric) AS new_price
            FROM audit_log
            WHERE entity_type = 'ads' AND entity_id = :ad_id
              AND operation_type IN ('INSERT', 'UPDATE')
              AND old_data -> 'price' IS DISTINCT FROM new_data -> 'price'
            ORDER BY changed_at, audit_id
        """), {"ad_id": ad_id}).mappings().all()
