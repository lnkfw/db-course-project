"""Run manually against an isolated Compose project on localhost:18089."""
import json
import os
import secrets
from urllib.error import HTTPError
from urllib.request import Request, build_opener, ProxyHandler


BASE = "http://127.0.0.1:" + os.getenv("MARKET_TEST_PORT", "18089")


def api(path, token=None, data=None, method=None, expected=None, total=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = "Bearer " + token
    body = None if data is None else json.dumps(data).encode()
    request = Request(BASE + "/api/v1/" + path, body, headers, method=method)
    try:
        with build_opener(ProxyHandler({})).open(request, timeout=10) as response:
            assert expected is None, path
            if total is not None:
                assert response.headers.get("X-Total-Count") == str(total), path
            return json.load(response) if response.status != 204 else None
    except HTTPError as exc:
        if exc.code != expected:
            raise AssertionError((path, exc.code, exc.read().decode())) from exc
        if expected in (403, 409, 422):
            detail = json.load(exc)["detail"]
            assert detail and not any(word in str(detail) for word in ("Traceback", "psycopg", "SQLSTATE"))


def register(name):
    credentials = dict(email=secrets.token_hex(8)+"@example.com", password=secrets.token_hex(12))
    api("auth/register", data=dict(credentials, display_name=name))
    return api("auth/login", data=credentials)["access_token"]


def run():
    before = api("reports/funnel")
    seller, buyer = register("Seller"), register("Buyer")
    assert api("users/me", seller, {"city": "Test"}, "PATCH")["city"] == "Test"
    category = api("categories")[0]["category_id"]
    title = secrets.token_hex(6)
    ad = api("ads", seller, dict(title=title, price=100, description="Test", category_id=category))
    aid = ad["ad_id"]
    categories = api("reports/categories")
    assert any(c["category_id"] == category and c["active_ads_count"] > 0 for c in categories)
    path = f"ads/{aid}"
    api(path, buyer, {"price": 99}, "PATCH", 403)
    api(path, seller, {"price": 75}, "PATCH")
    assert float(api(f"ads?q={title}&limit=1")[0]["price"]) == 75
    assert api(f"ads?q={title}&limit=1&page=2") == []
    api(f"favorites/{aid}", seller, method="PUT", expected=403)
    for _ in range(2):
        api(f"favorites/{aid}", buyer, method="PUT")
    assert len(api("favorites", buyer)) == 1
    for status in ("hidden", "active"):
        api(path+"/visibility", seller, {"status": status}, "PATCH")
        assert bool(api("favorites", buyer)) == (status == "active")
    print("PASS profile, ads, favorites")
    chat = api(path+"/chat", buyer, {})["chat_id"]
    assert api(path+"/chat", buyer, {})["chat_id"] == chat
    messages = f"chats/{chat}/messages"
    api(messages, buyer, {"text": "Hello"})
    api(f"chats/{chat}/read", buyer, method="PATCH")
    assert api(messages, seller)[0]["read_at"] is None
    api(f"chats/{chat}/read", seller, method="PATCH")
    assert api(messages, buyer)[0]["read_at"]
    api(messages, buyer, {"text": "Second"})
    assert api("chats?unread_only=true&limit=1", seller, total=1)[0]["chat_id"] == chat
    assert api("chats?page=2&limit=1", seller, total=1) == []
    assert api(messages+"?limit=1&page=2", seller, total=2)[0]["text"] == "Second"
    assert api(messages+"?sort=newest&limit=1", seller)[0]["text"] == "Second"
    assert api(messages+"?q=HELLO", seller, total=1)[0]["text"] == "Hello"
    assert len(api(messages, seller)) == 2
    print("PASS chat, recipient read_at")
    deal = api(path+"/deals", buyer, {})["deal_id"]
    api(f"deals/{deal}/cancel", buyer, {}, "PATCH")
    deal = api(path+"/deals", buyer, {})["deal_id"]
    api(f"deals/{deal}/accept", buyer, method="PATCH", expected=422)
    api(f"deals/{deal}/accept", seller, method="PATCH")
    for token, status in [(seller, "accepted"), (buyer, "completed")]:
        assert api(f"deals/{deal}/confirm", token, method="PATCH")["status"] == status
    review = f"deals/{deal}/reviews"
    api(review, buyer, {"rating": 5})
    api(review, buyer, {"rating": 5}, expected=409)
    assert api("users/{}/public".format(ad["seller_id"]))["rating"] == 5
    assert api("deals?limit=1&page=2", seller, total=2)[0]["status"] == "cancelled"
    assert api("deals?status=completed&limit=1", buyer, total=1)[0]["deal_id"] == deal
    reviews = f"users/{ad['seller_id']}/reviews"
    assert api(reviews+"?limit=1&rating=5", total=1)[0]["rating"] == 5
    assert api(reviews+"?rating=1", total=0) == []
    assert api(reviews+"?page=2&limit=1", total=1) == []
    for endpoint in ["chats", messages, "deals", reviews]:
        api(endpoint+"?limit=101", buyer, expected=422)
        api(endpoint+"?page=0", buyer, expected=422)
    print("PASS deals, reviews, pagination")
    events = api(f"reports/price-history/{aid}")
    assert [float(e["new_price"]) for e in events] == [100, 75]
    assert all(set(e) == {"changed_at", "old_price", "new_price"} for e in events)
    api("reports/price-history/9223372036854775807", expected=404)
    api("reports/sellers?limit=0", expected=422)
    rows = api("reports/sellers?limit=100")
    row = next(r for r in rows if r["seller_id"] == ad["seller_id"])
    assert row["completed_deals"] == row["review_count"] == 1
    assert float(row["average_rating"]) == 5
    assert set(row) == {"seller_rank", "seller_id", "completed_deals", "average_rating", "review_count"}
    after = api("reports/funnel")
    assert {key: after[key] - before[key] for key in after} == {
        "ads_count": 1, "chats_count": 1, "deals_count": 2, "completed_count": 1, "reviews_count": 1
    }
    print("PASS reports")


if __name__ == "__main__":
    run()
