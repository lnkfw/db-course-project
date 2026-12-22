import os
import threading
from pathlib import Path
from types import SimpleNamespace

import psycopg
import pytest
from dotenv import load_dotenv
from psycopg.conninfo import conninfo_to_dict

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")


def _admin_kwargs():
    if os.getenv("TEST_DATABASE_URL"):
        return conninfo_to_dict(os.environ["TEST_DATABASE_URL"])
    return {
        "host": os.getenv("TEST_DB_HOST", os.getenv("DB_HOST", "localhost")),
        "port": int(os.getenv("TEST_DB_PORT", os.getenv("DB_PORT", "5432"))),
        "dbname": os.getenv("TEST_DB_NAME", os.getenv("DB_NAME", "ads_db_test")),
        "user": os.getenv("TEST_DB_ADMIN_USER", os.getenv("DB_ADMIN_USER", "postgres")),
        "password": os.getenv("TEST_DB_ADMIN_PASSWORD", os.getenv("DB_ADMIN_PASSWORD", "")),
    }


ADMIN = _admin_kwargs()
APP = {
    **ADMIN,
    "user": os.getenv("TEST_DB_USER", os.getenv("DB_USER", "ads_app")),
    "password": os.getenv(
        "TEST_DB_PASSWORD", os.getenv("APP_PASSWORD", os.getenv("DB_PASSWORD", ""))
    ),
}

if "test" not in str(ADMIN.get("dbname", "")).lower() and os.getenv("ALLOW_NON_TEST_DB") != "1":
    pytest.exit(
        "Тесты очищают таблицы. Укажите отдельную тестовую БД (TEST_DB_NAME / "
        "TEST_DATABASE_URL, имя должно содержать 'test') или задайте ALLOW_NON_TEST_DB=1.",
        returncode=2,
    )


@pytest.fixture
def admin():
    with psycopg.connect(**ADMIN) as conn:
        yield conn


@pytest.fixture
def app():
    with psycopg.connect(**APP) as conn:
        yield conn


@pytest.fixture(autouse=True)
def clean_database(admin):
    admin.execute(
        "TRUNCATE TABLE audit_log, reviews, deals, messages, chats, favorites, "
        "ad_images, ads, user_profiles, categories, users RESTART IDENTITY CASCADE"
    )
    admin.commit()


@pytest.fixture
def m(app, admin):
    def make_user(email):
        user_id = app.execute(
            "INSERT INTO users (email, password_hash) VALUES (%s, 'hash') RETURNING user_id",
            (email,),
        ).fetchone()[0]
        app.commit()
        return user_id

    seller, buyer, stranger = [
        make_user(f"{name}@test.local") for name in ("seller", "buyer", "stranger")
    ]
    category_id = admin.execute(
        "INSERT INTO categories (name) VALUES ('Test category') RETURNING category_id"
    ).fetchone()[0]
    admin.commit()
    return SimpleNamespace(seller=seller, buyer=buyer, stranger=stranger, cat=category_id)


def q(conn, sql, params=(), commit=False):
    result = conn.execute(sql, params).fetchone()
    if commit:
        conn.commit()
    return result


def val(conn, sql, params=(), commit=False):
    return q(conn, sql, params, commit)[0]


def set_actor(conn, user_id):
    conn.execute("SELECT set_config('app.user_id', %s, true)", (str(user_id),))


def fails(conn, sql, params, code):
    with pytest.raises(psycopg.Error) as exc:
        conn.execute(sql, params)
    assert exc.value.sqlstate == code
    conn.rollback()


def make_ad(conn, seller, category_id, price=1000):
    set_actor(conn, seller)
    return val(
        conn,
        "INSERT INTO ads (seller_id, category_id, title, description, price) "
        "VALUES (%s, %s, 'Test ad', 'Description', %s) RETURNING ad_id",
        (seller, category_id, price),
        commit=True,
    )


def make_deal(conn, ad_id, buyer):
    return val(conn, "SELECT request_deal(%s, %s)", (ad_id, buyer), commit=True)


def run_race(calls):
    barrier = threading.Barrier(len(calls))
    results = [None] * len(calls)

    def worker(index, sql, params):
        with psycopg.connect(**APP) as conn:
            conn.execute("SET statement_timeout = '5000ms'")
            barrier.wait(timeout=10)
            try:
                value = conn.execute(sql, params).fetchone()[0]
                conn.commit()
                results[index] = ("ok", value)
            except psycopg.Error as exc:
                conn.rollback()
                results[index] = ("err", exc.sqlstate)
            except Exception as exc:
                conn.rollback()
                results[index] = ("error", repr(exc))

    threads = [
        threading.Thread(target=worker, args=(index, sql, params))
        for index, (sql, params) in enumerate(calls)
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=20)
        assert not thread.is_alive()
    return results


def test_deal_lifecycle_audit_and_review(app, admin, m):
    ad_id = make_ad(app, m.seller, m.cat, 1000)
    deal_id = make_deal(app, ad_id, m.buyer)
    assert q(app, "SELECT status, deal_price FROM deals WHERE deal_id = %s", (deal_id,)) == (
        "pending",
        1000,
    )
    assert val(app, "SELECT status FROM ads WHERE ad_id = %s", (ad_id,)) == "reserved"

    deal_audit = q(
        admin,
        "SELECT operation_type, actor_user_id, old_data, new_data->>'status', "
        "changed_at IS NOT NULL FROM audit_log "
        "WHERE entity_type = 'deals' AND entity_id = %s ORDER BY audit_id",
        (deal_id,),
    )
    assert deal_audit == ("INSERT", m.buyer, None, "pending", True)
    assert q(
        admin,
        "SELECT actor_user_id, old_data->>'status', new_data->>'status' FROM audit_log "
        "WHERE entity_type = 'ads' AND entity_id = %s ORDER BY audit_id DESC",
        (ad_id,),
    ) == (m.buyer, "active", "reserved")

    fails(app, "SELECT accept_deal(%s, %s)", (deal_id, m.buyer), "DB006")
    assert val(app, "SELECT accept_deal(%s, %s)", (deal_id, m.seller), commit=True) == "accepted"
    assert q(app, "SELECT status, accepted_at IS NOT NULL FROM deals WHERE deal_id = %s", (deal_id,)) == (
        "accepted",
        True,
    )
    assert val(app, "SELECT confirm_deal(%s, %s)", (deal_id, m.buyer), commit=True) == "accepted"
    assert val(app, "SELECT confirm_deal(%s, %s)", (deal_id, m.seller), commit=True) == "completed"
    assert q(
        app,
        "SELECT d.status, a.status FROM deals d JOIN ads a USING (ad_id) WHERE d.deal_id = %s",
        (deal_id,),
    ) == ("completed", "sold")
    assert q(
        admin,
        "SELECT actor_user_id, old_data->>'status', new_data->>'status' FROM audit_log "
        "WHERE entity_type = 'deals' AND entity_id = %s ORDER BY audit_id DESC",
        (deal_id,),
    ) == (m.seller, "accepted", "completed")

    review_id = val(app, "SELECT submit_review(%s, %s, 5, '  Great deal  ')", (deal_id, m.buyer), commit=True)
    assert q(app, "SELECT rating, comment FROM reviews WHERE review_id = %s", (review_id,)) == (5, "Great deal")
    second_id = val(app, "SELECT submit_review(%s, %s, 4, '   ')", (deal_id, m.seller), commit=True)
    assert q(app, "SELECT rating, comment FROM reviews WHERE review_id = %s", (second_id,)) == (4, None)

    ad2 = make_ad(app, m.seller, m.cat, 500)
    d2 = make_deal(app, ad2, m.buyer)
    assert val(app, "SELECT cancel_deal(%s, %s, '  changed mind  ')", (d2, m.buyer), commit=True) == "cancelled"
    assert q(app, "SELECT status, cancelled_by_user_id, cancel_reason FROM deals WHERE deal_id = %s", (d2,)) == (
        "cancelled",
        m.buyer,
        "changed mind",
    )
    assert val(app, "SELECT status FROM ads WHERE ad_id = %s", (ad2,)) == "active"

    set_actor(app, m.seller)
    app.execute("UPDATE ads SET price = 900 WHERE ad_id = %s", (ad2,))
    app.commit()
    d3 = make_deal(app, ad2, m.buyer)
    assert val(app, "SELECT deal_price FROM deals WHERE deal_id = %s", (d3,)) == 900
    assert val(app, "SELECT deal_price FROM deals WHERE deal_id = %s", (d2,)) == 500
    assert val(app, "SELECT accept_deal(%s, %s)", (d3, m.seller), commit=True) == "accepted"
    assert val(app, "SELECT cancel_deal(%s, %s, '   ')", (d3, m.seller), commit=True) == "cancelled"
    assert q(app, "SELECT status, cancel_reason FROM deals WHERE deal_id = %s", (d3,)) == ("cancelled", None)


def test_error_codes(app, admin, m):
    ad_id = make_ad(app, m.seller, m.cat)
    fails(app, "SELECT request_deal(999999, %s)", (m.buyer,), "DB001")
    fails(app, "SELECT request_deal(%s, %s)", (ad_id, m.seller), "DB003")
    fails(app, "SELECT request_deal(%s, NULL)", (ad_id,), "DB002")
    fails(app, "SELECT request_deal(%s, 999999)", (ad_id,), "DB002")

    inactive = val(
        app,
        "INSERT INTO users (email, password_hash) VALUES ('inactive@test.local', 'hash') RETURNING user_id",
        commit=True,
    )
    admin.execute("UPDATE users SET is_active = false WHERE user_id = %s", (inactive,))
    admin.commit()
    fails(app, "SELECT request_deal(%s, %s)", (ad_id, inactive), "DB002")

    fails(app, "SELECT accept_deal(999999, %s)", (m.seller,), "DB005")
    deal_id = make_deal(app, ad_id, m.buyer)
    fails(app, "SELECT request_deal(%s, %s)", (ad_id, m.stranger), "DB004")
    fails(app, "SELECT accept_deal(%s, %s)", (deal_id, m.buyer), "DB006")
    fails(app, "SELECT accept_deal(%s, %s)", (deal_id, m.stranger), "DB006")
    assert val(app, "SELECT accept_deal(%s, %s)", (deal_id, m.seller), commit=True) == "accepted"
    fails(app, "SELECT submit_review(%s, %s, 5, 'early')", (deal_id, m.buyer), "DB005")

    ad2 = make_ad(app, m.seller, m.cat)
    d2 = make_deal(app, ad2, m.buyer)
    fails(app, "SELECT confirm_deal(%s, %s)", (d2, m.buyer), "DB005")
    fails(app, "SELECT confirm_deal(%s, %s)", (d2, m.stranger), "DB006")

    assert val(app, "SELECT confirm_deal(%s, %s)", (deal_id, m.buyer), commit=True) == "accepted"
    assert val(app, "SELECT confirm_deal(%s, %s)", (deal_id, m.seller), commit=True) == "completed"
    fails(app, "SELECT confirm_deal(%s, %s)", (deal_id, m.seller), "DB005")
    fails(app, "SELECT cancel_deal(%s, %s, 'late')", (deal_id, m.buyer), "DB005")

    fails(app, "SELECT submit_review(%s, %s, 0, 'bad')", (deal_id, m.buyer), "DB005")
    fails(app, "SELECT submit_review(%s, %s, 5, 'stranger')", (deal_id, m.stranger), "DB006")
    val(app, "SELECT submit_review(%s, %s, 5, 'ok')", (deal_id, m.buyer), commit=True)
    fails(app, "SELECT submit_review(%s, %s, 4, 'again')", (deal_id, m.buyer), "DB007")

    hidden_ad = make_ad(app, m.seller, m.cat)
    set_actor(app, m.seller)
    app.execute("UPDATE ads SET status = 'hidden' WHERE ad_id = %s", (hidden_ad,))
    app.commit()
    fails(app, "SELECT request_deal(%s, %s)", (hidden_ad, m.buyer), "DB001")


def test_guards_grants_and_read_at(app, admin, m):
    ad_id = make_ad(app, m.seller, m.cat)
    deal_id = make_deal(app, ad_id, m.buyer)

    for sql, params in [
        ("INSERT INTO deals (ad_id, buyer_id, status, deal_price) VALUES (%s, %s, 'pending', 1)", (ad_id, m.stranger)),
        ("UPDATE deals SET status = 'cancelled'", ()),
        ("DELETE FROM deals", ()),
        ("INSERT INTO audit_log (entity_type, entity_id, operation_type) VALUES ('ads', 1, 'INSERT')", ()),
        ("UPDATE audit_log SET actor_user_id = NULL", ()),
        ("INSERT INTO categories (name) VALUES ('Forbidden')", ()),
        ("UPDATE users SET is_active = false WHERE user_id = %s", (m.buyer,)),
        ("DELETE FROM ads WHERE ad_id = %s", (ad_id,)),
    ]:
        fails(app, sql, params, "42501")

    fails(admin, "UPDATE deals SET deal_price = 1 WHERE deal_id = %s", (deal_id,), "DB006")
    fails(admin, "UPDATE ads SET title = 'Changed' WHERE ad_id = %s", (ad_id,), "DB005")
    fails(
        admin,
        "INSERT INTO ads (seller_id, category_id, title, description, price) "
        "VALUES (%s, %s, 'Bad price', 'x', -1)",
        (m.seller, m.cat),
        "23514",
    )

    chat_id = val(app, "INSERT INTO chats (ad_id, buyer_id) VALUES (%s, %s) RETURNING chat_id", (ad_id, m.buyer), commit=True)
    msg_id = val(
        app,
        "INSERT INTO messages (chat_id, sender_id, body) VALUES (%s, %s, 'hello') RETURNING message_id",
        (chat_id, m.buyer),
        commit=True,
    )
    fails(app, "UPDATE messages SET body = 'changed' WHERE message_id = %s", (msg_id,), "42501")
    set_actor(app, m.buyer)
    fails(app, "UPDATE messages SET read_at = NOW() WHERE message_id = %s", (msg_id,), "DB006")
    set_actor(app, m.stranger)
    fails(app, "UPDATE messages SET read_at = NOW() WHERE message_id = %s", (msg_id,), "DB006")
    set_actor(app, m.seller)
    assert val(
        app,
        "UPDATE messages SET read_at = NOW() WHERE message_id = %s RETURNING read_at >= sent_at",
        (msg_id,),
        commit=True,
    ) is True
    set_actor(app, m.seller)
    fails(app, "UPDATE messages SET read_at = NOW() WHERE message_id = %s", (msg_id,), "DB005")
    fails(admin, "UPDATE messages SET body = 'changed' WHERE message_id = %s", (msg_id,), "DB006")


def test_transaction_rollback(app, admin, m):
    before = val(admin, "SELECT COUNT(*) FROM audit_log")
    set_actor(app, m.seller)
    ad_id = val(
        app,
        "INSERT INTO ads (seller_id, category_id, title, description, price) "
        "VALUES (%s, %s, 'Rollback ad', 'x', 10) RETURNING ad_id",
        (m.seller, m.cat),
    )
    val(app, "SELECT request_deal(%s, %s)", (ad_id, m.buyer))
    fails(app, "SELECT request_deal(%s, %s)", (ad_id, m.stranger), "DB004")
    assert val(admin, "SELECT COUNT(*) FROM audit_log") == before
    assert val(admin, "SELECT COUNT(*) FROM ads WHERE title = 'Rollback ad'") == 0
    assert val(admin, "SELECT COUNT(*) FROM deals") == 0


def test_concurrent_request_deal(app, admin, m):
    ad_id = make_ad(app, m.seller, m.cat)
    results = run_race([
        ("SELECT request_deal(%s, %s)", (ad_id, m.buyer)),
        ("SELECT request_deal(%s, %s)", (ad_id, m.stranger)),
    ])
    assert all(result is not None for result in results), results
    assert [result[0] for result in results].count("ok") == 1
    assert [result[1] for result in results if result[0] == "err"] == ["DB004"]
    assert val(admin, "SELECT COUNT(*) FROM deals WHERE ad_id = %s", (ad_id,)) == 1
    assert val(admin, "SELECT status FROM ads WHERE ad_id = %s", (ad_id,)) == "reserved"
    deal_id = val(admin, "SELECT deal_id FROM deals WHERE ad_id = %s", (ad_id,))
    actor = val(
        admin,
        "SELECT actor_user_id FROM audit_log WHERE entity_type = 'deals' "
        "AND entity_id = %s AND operation_type = 'INSERT'",
        (deal_id,),
    )
    assert actor in (m.buyer, m.stranger)


def test_concurrent_confirm_and_cancel(app, admin, m):
    ad_id = make_ad(app, m.seller, m.cat)
    deal_id = make_deal(app, ad_id, m.buyer)
    assert val(app, "SELECT accept_deal(%s, %s)", (deal_id, m.seller), commit=True) == "accepted"
    results = run_race([
        ("SELECT confirm_deal(%s, %s)", (deal_id, m.buyer)),
        ("SELECT confirm_deal(%s, %s)", (deal_id, m.seller)),
    ])
    assert sorted(result[1] for result in results) == ["accepted", "completed"]
    assert q(
        app,
        "SELECT d.status, a.status FROM deals d JOIN ads a USING (ad_id) WHERE d.deal_id = %s",
        (deal_id,),
    ) == ("completed", "sold")

    ad2 = make_ad(app, m.seller, m.cat)
    d2 = make_deal(app, ad2, m.buyer)
    assert val(app, "SELECT accept_deal(%s, %s)", (d2, m.seller), commit=True) == "accepted"
    results = run_race([
        ("SELECT cancel_deal(%s, %s, 'race')", (d2, m.buyer)),
        ("SELECT confirm_deal(%s, %s)", (d2, m.seller)),
    ])
    assert results[0] == ("ok", "cancelled")
    assert results[1] in (("ok", "accepted"), ("err", "DB005"))
    assert q(
        app,
        "SELECT d.status, a.status FROM deals d JOIN ads a USING (ad_id) WHERE d.deal_id = %s",
        (d2,),
    ) == ("cancelled", "active")


def test_migration_indexes_exist(admin):
    names = {
        row[0]
        for row in admin.execute(
            "SELECT indexname FROM pg_indexes WHERE schemaname = 'public'"
        ).fetchall()
    }
    assert {
        "ix_ads_status_category_created",
        "ix_deals_buyer_created",
        "ix_deals_ad_status",
        "ix_favorites_ad",
        "ix_chats_ad",
        "ix_messages_chat_sent",
        "ix_reviews_author",
    } <= names
