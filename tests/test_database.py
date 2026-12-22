import os
import threading
import uuid
import psycopg
import pytest


DB_URL = os.getenv("TEST_DATABASE_URL")

pytestmark = pytest.mark.skipif(
    not DB_URL,
    reason="Set TEST_DATABASE_URL to run PostgreSQL tests",
)


def connect():
    """Open a new connection to the dedicated test database."""
    return psycopg.connect(DB_URL)


def get_test_user_and_category(conn):
    with conn.cursor() as cur:
        cur.execute("SELECT user_id FROM users ORDER BY user_id LIMIT 1")
        user_row = cur.fetchone()
        cur.execute("SELECT category_id FROM categories ORDER BY category_id LIMIT 1")
        category_row = cur.fetchone()

    if user_row is None or category_row is None:
        pytest.skip("The test database must contain at least one user and category")

    return user_row[0], category_row[0]


def test_negative_ad_price_is_rejected():
    with connect() as conn:
        seller_id, category_id = get_test_user_and_category(conn)

        with conn.cursor() as cur:
            with pytest.raises(psycopg.errors.CheckViolation):
                cur.execute(
                    """
                    INSERT INTO ads
                        (seller_id, category_id, title, description, price)
                    VALUES (%s, %s, 'negative-price-test', 'constraint test', -1)
                    """,
                    (seller_id, category_id),
                )


def test_transaction_rollback_leaves_no_insert():
    marker = "rollback-" + str(uuid.uuid4())

    with connect() as conn:
        seller_id, category_id = get_test_user_and_category(conn)

        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO ads (seller_id, category_id, title, description, price)
                VALUES (%s, %s, %s, 'rollback test', 10)
                """,
                (seller_id, category_id, marker),
            )
        conn.rollback()

    with connect() as check_conn:
        with check_conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM ads WHERE title = %s", (marker,))
            assert cur.fetchone()[0] == 0


def test_confirm_deal_rejects_non_participant():
    with connect() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT d.deal_id, d.buyer_id, a.seller_id
                FROM deals AS d
                JOIN ads AS a ON a.ad_id = d.ad_id
                WHERE d.status = 'accepted'
                LIMIT 1
                """
            )
            row = cur.fetchone()

            if row is None:
                pytest.skip("No accepted deal in the test dataset")

            deal_id, buyer_id, seller_id = row

            cur.execute(
                """
                SELECT user_id
                FROM users
                WHERE user_id NOT IN (%s, %s)
                ORDER BY user_id
                LIMIT 1
                """,
                (buyer_id, seller_id),
            )
            outsider_row = cur.fetchone()

            if outsider_row is None:
                pytest.skip("No outsider user is available")

            outsider_id = outsider_row[0]

            with pytest.raises(psycopg.Error) as exc_info:
                cur.execute("SELECT confirm_deal(%s, %s)", (deal_id, outsider_id))

            assert exc_info.value.sqlstate == "DB006"


def test_two_concurrent_active_deals_for_one_ad():
    with connect() as setup_conn:
        with setup_conn.cursor() as cur:
            cur.execute(
                """
                SELECT a.ad_id, a.seller_id, a.price
                FROM ads AS a
                WHERE a.status = 'active'
                  AND NOT EXISTS (
                      SELECT 1
                      FROM deals AS d
                      WHERE d.ad_id = a.ad_id
                        AND d.status IN ('pending', 'accepted')
                  )
                ORDER BY a.ad_id
                LIMIT 1
                """
            )
            ad_row = cur.fetchone()

            if ad_row is None:
                pytest.skip("No active ad without an active deal is available")

            ad_id, seller_id, ad_price = ad_row

            cur.execute(
                """
                SELECT user_id
                FROM users
                WHERE user_id <> %s
                ORDER BY user_id
                LIMIT 2
                """,
                (seller_id,),
            )
            buyers = [row[0] for row in cur.fetchall()]

            if len(buyers) != 2:
                pytest.skip("Two buyer accounts are required")

    barrier = threading.Barrier(2)
    outcomes = []
    created_deal_ids = []
    lock = threading.Lock()

    def worker(buyer_id):
        result = None
        created_id = None

        try:
            with connect() as conn:
                with conn.cursor() as cur:
                    barrier.wait(timeout=10)
                    cur.execute(
                        """
                        INSERT INTO deals (ad_id, buyer_id, status, deal_price)
                        VALUES (%s, %s, 'pending', %s)
                        RETURNING deal_id
                        """,
                        (ad_id, buyer_id, ad_price),
                    )
                    created_id = cur.fetchone()[0]
            result = "committed"

        except psycopg.errors.UniqueViolation:
            result = "unique_violation"
        except Exception as exc:
            result = type(exc).__name__

        with lock:
            outcomes.append(result)
            if created_id is not None:
                created_deal_ids.append(created_id)

    threads = [
        threading.Thread(target=worker, args=(buyer_id,))
        for buyer_id in buyers
    ]

    try:
        for thread in threads:
            thread.start()

        for thread in threads:
            thread.join(timeout=20)

        assert all(not thread.is_alive() for thread in threads), (
            "A concurrency-test worker did not finish"
        )
        assert len(outcomes) == 2, outcomes
        assert outcomes.count("committed") == 1, outcomes
        assert outcomes.count("unique_violation") == 1, outcomes

    finally:
        if created_deal_ids:
            with connect() as cleanup_conn:
                with cleanup_conn.cursor() as cur:
                    cur.execute(
                        "DELETE FROM deals WHERE deal_id = ANY(%s)",
                        (created_deal_ids,),
                    )
