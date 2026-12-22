import json
import os
import secrets
import unittest
from urllib.request import ProxyHandler, build_opener

from marketplace_smoke import BASE, api, register, run


@unittest.skipUnless(os.environ.get("MARKET_TEST_PORT"), "Use backend/tests/run_tests.py")
class MarketplaceTests(unittest.TestCase):
    def test_marketplace_and_reports(self):
        run()

    def test_authentication(self):
        api("users/me", expected=401)
        api("ads/my", "invalid", expected=401)
        api("deals", expected=401)
        credentials = dict(email=secrets.token_hex(8)+"@example.com", password=secrets.token_hex(12))
        account = dict(credentials, display_name="Test")
        api("auth/register", data=account)
        api("auth/register", data=account, expected=409)
        api("auth/login", data=dict(credentials, password="incorrect123"), expected=401)

    def test_filter_sort_and_pages(self):
        owner = register("Seller")
        first, second = [c["category_id"] for c in api("categories")[:2]]
        prefix = "Search" + secrets.token_hex(5)
        for price, category in [(30, first), (10, first), (20, first), (15, second)]:
            api("ads", owner, dict(title=prefix, description="Test", category_id=category, price=price))
        path = f"ads?q={prefix.lower()}&category_id={first}"
        for page, prices in [(1, [10, 20]), (2, [30]), (3, [])]:
            rows = api(f"{path}&sort=price_asc&limit=2&page={page}", total=3)
            self.assertEqual([float(a["price"]) for a in rows], prices)
        rows = api(path+"&sort=price_desc", total=3)
        self.assertEqual([float(a["price"]) for a in rows], [30, 20, 10])
        for param in ["page=0", "limit=101", "sort=bad", "category_id=0"]:
            api("ads?"+param, expected=422)

    def test_private_chat(self):
        owner, buyer, other = register("Seller"), register("Buyer"), register("Other")
        path = self.create_ad(owner)
        api(path+"/chat", owner, {}, expected=403)
        chat = api(path+"/chat", buyer, {})["chat_id"]
        messages = f"chats/{chat}/messages"
        api(messages, buyer, {"text": "Hello"})
        api(messages, other, expected=404)
        api(messages, other, {"text": "Test"}, expected=404)
        api(f"chats/{chat}/read", other, method="PATCH", expected=404)
        history = api(messages, owner)
        self.assertEqual(len(history), 1)
        self.assertIsNone(history[0]["read_at"])

    def test_read_only_open_page(self):
        owner, buyer = register("Seller"), register("Buyer")
        chat = api(self.create_ad(owner) + "/chat", buyer, {})["chat_id"]
        messages = f"chats/{chat}/messages"
        for text in ("First", "Second", "Third"):
            api(messages, buyer, {"text": text})
        page = api(messages + "?sort=newest&limit=2", owner, total=3)
        ids = "&".join(f"message_ids={item['message_id']}" for item in page)
        api(f"chats/{chat}/read?{ids}", owner, method="PATCH")
        history = api(messages, buyer)
        self.assertEqual([bool(m["read_at"]) for m in history], [False, True, True])
        self.assertEqual(api("chats", owner)[0]["unread"], 1)

    def create_ad(self, owner):
        data = dict(title="Item", price=50, description="Test",
                    category_id=api("categories")[0]["category_id"])
        return "ads/" + str(api("ads", owner, data)["ad_id"])

    def test_deal_guards_and_rollback(self):
        seller, buyer, other = register("Seller"), register("Buyer"), register("Other")
        path = self.create_ad(seller)
        api(path+"/deals", seller, {}, expected=403)
        deal = api(path+"/deals", buyer, {})["deal_id"]
        api(path+"/deals", other, {}, expected=409)
        api(path, seller, {"price": 5}, "PATCH", 409)
        api(path+"/visibility", seller, {"status": "hidden"}, "PATCH", 409)
        api(f"deals/{deal}/cancel", other, {}, "PATCH", 422)
        api(f"deals/{deal}/reviews", buyer, {"rating": 5}, expected=409)
        self.assertEqual(api("deals", buyer)[0]["status"], "pending")
        self.assertEqual(len(api("deals", seller)), 1)
        self.assertEqual(api("deals", other), [])
        api(f"deals/{deal}/cancel", buyer, {}, "PATCH")
        ad = api(path)
        self.assertEqual(ad["status"], "active")
        self.assertEqual(float(ad["price"]), 50)

    def test_openapi(self):
        with build_opener(ProxyHandler({})).open(BASE + "/openapi.json", timeout=10) as res:
            paths = json.load(res)["paths"]
        for path in ["categories", "sellers", "funnel", "price-history/{ad_id}"]:
            self.assertIn("get", paths["/api/v1/reports/"+path])
        self.assertIn("post", paths["/api/v1/ads"])
