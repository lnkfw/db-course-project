import os

import psycopg
import pytest


@pytest.fixture
def conn():
    database_url = os.getenv("TEST_DATABASE_URL")

    if not database_url:
        pytest.skip("TEST_DATABASE_URL is not configured")

    connection = psycopg.connect(database_url)

    try:
        yield connection
    finally:
        connection.close()


def test_demo_deal_and_ad_statuses_are_consistent(conn):
    with conn.cursor() as cur:
        cur.execute("""
            SELECT COUNT(*)
            FROM deals d
            JOIN ads a ON a.ad_id = d.ad_id
            WHERE d.ad_id <= 500
              AND (
                (d.status IN ('pending', 'accepted')
                    AND a.status <> 'reserved')
                OR
                (d.status = 'completed' AND a.status <> 'sold')
                OR
                (d.status = 'cancelled' AND a.status <> 'active')
              )
        """)
        assert cur.fetchone()[0] == 0

        cur.execute("""
            SELECT status, COUNT(*)
            FROM deals
            WHERE ad_id <= 500
            GROUP BY status
        """)
        distribution = dict(cur.fetchall())

    assert distribution == {
        "pending": 100,
        "accepted": 100,
        "completed": 200,
        "cancelled": 100,
    }


def test_q3_returns_categories_with_at_least_three_completed_deals(conn):
    with conn.cursor() as cur:
        cur.execute("""
            SELECT c.category_id, COUNT(d.deal_id)
            FROM categories c
            JOIN ads a ON a.category_id = c.category_id
            JOIN deals d ON d.ad_id = a.ad_id
            WHERE d.status = 'completed'
            GROUP BY c.category_id
            HAVING COUNT(d.deal_id) >= 3
        """)
        rows = cur.fetchall()

    assert rows
    assert all(count >= 3 for _, count in rows)


def test_q6_buyer_reviews_match_seller_reputation_view(conn):
    with conn.cursor() as cur:
        cur.execute("""
            SELECT
                u.user_id,
                COUNT(DISTINCT d.deal_id)
                    FILTER (WHERE d.status = 'completed'),
                ROUND(AVG(r.rating)::numeric, 2),
                COUNT(DISTINCT r.review_id)
            FROM users u
            LEFT JOIN ads a ON a.seller_id = u.user_id
            LEFT JOIN deals d ON d.ad_id = a.ad_id
            LEFT JOIN reviews r
              ON r.deal_id = d.deal_id
             AND r.author_id = d.buyer_id
            GROUP BY u.user_id
            ORDER BY u.user_id
        """)
        q6_rows = cur.fetchall()

        cur.execute("""
            SELECT seller_id, completed_deals, average_rating, reviews_count
            FROM v_seller_reputation
            ORDER BY seller_id
        """)
        view_rows = cur.fetchall()

    assert q6_rows == view_rows