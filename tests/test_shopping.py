import asyncio
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from yolkee import meals, shopping  # noqa: E402


def test_search_results_are_clean_and_sorted():
    s = shopping.new_search("noise cancelling headphones")
    shopping.save_results(s["id"], [
        {"title": "Sony WH-1000XM5", "rating": "4.7", "sponsored": True, "image": "https://img.example.com/a.jpg",
         "offers": [{"store": "Amazon", "price": "$348.00", "url": "https://amazon.com/x"},
                    {"store": "Best Buy", "price": 329.99, "url": "https://bestbuy.com/x"},
                    {"store": "Bad", "price": "n/a"}]},
        {"title": ""}, {"title": "Bose QC45", "offers": [{"store": "Target", "price": "279"}]},
    ] + [{"title": f"Extra {i}", "offers": []} for i in range(8)])
    r = next(x for x in shopping.searches() if x["id"] == s["id"])
    assert r["status"] == "ready" and len(r["results"]) <= 6
    top = r["results"][0]
    assert [o["store"] for o in top["offers"]] == ["Best Buy", "Amazon"] and top["low"] == 329.99 and top["high"] == 348.0
    assert top["sponsored"] and top["rating"] == 4.7


def test_order_moves_forward_only():
    s = shopping.new_search("mug")
    shopping.save_results(s["id"], [{"title": "Mug", "offers": [{"store": "Target", "price": 12, "url": "https://target.com/m"}]}])
    o = shopping.new_order(s["id"], 0, 0)
    shopping.record(o["id"], "ordered", order_no="123-45", total="$13.07", eta="2026-10-21")
    shopping.record(o["id"], "shipped", carrier="UPS", tracking="1Z999")
    shopping.record(o["id"], "ordered")                        # late news doesn't move it back
    got = next(x for x in shopping.orders() if x["id"] == o["id"])
    assert got["status"] == "shipped" and got["total"] == 13.07 and got["tracking"] == "1Z999"
    assert [e["status"] for e in got["events"]] == ["ordered", "shipped"]
    assert "browser_request_purchase" in shopping.buy_prompt(got, shopping.profile())


def test_shipping_profile_and_meals():
    p = shopping.save_profile("Sam Lee", "555-0100", "", {"street": "1 Main St", "city": "Boston", "state": "massachusetts", "zip": "02115"})
    assert p["address"]["state"] == "MA" and "Boston" in p["line"]
    m = meals.add("oatmeal with berries", "Breakfast")
    meals.estimate(m["id"], 350, 10, 60, 7, ["oatmeal", "berries"])
    v = meals.view()
    assert v["totals"]["kcal"] == 350 and v["today"][0]["items"] == ["oatmeal", "berries"] and v["daily"][-1]["kcal"] == 350


def test_meal_patterns_after_a_week():
    import time as _t
    from datetime import date, timedelta
    lst = []
    for i in range(1, 9):
        d = date.today() - timedelta(days=i)
        ts = _t.mktime(d.timetuple()) + 12.5 * 3600
        lst.append({"id": f"m{i}", "text": "salad", "kind": "Lunch", "at": ts, "day": d.isoformat(), "photo": "",
                    "items": [], "kcal": 500, "protein": 20, "carbs": 40, "fat": 10, "estimated": True})
    meals._write(lst)
    p = meals.patterns()
    assert p["ready"] and p["days"] == 8 and p["streak"] == 8 and p["usual"]["Lunch"] == "12:30 PM" and p["avg_kcal"] == 500
    assert "meal plan" in meals.plan_prompt()


def test_saved_addresses_are_picked_not_retyped():
    saved = {"Home": {"street": "9 Elm St", "city": "Springfield", "state": "IL", "zip": "62701"},
             "Work": {"street": "100 Main St", "city": "Springfield", "state": "IL", "zip": "62701"}}
    me = {"name": "Jordan Lee", "phone": "555-0101", "email": "c@example.com"}
    p = shopping.profile(saved, me)
    assert p["choice"] == "Home" and "9 Elm St" in p["line"] and p["name"] == "Jordan Lee" and len(p["saved"]) == 2
    p = shopping.save_profile(choice="Work", saved=saved, me=me)
    assert "100 Main St" in p["line"] and p["phone"] == "555-0101"
    p = shopping.save_profile(choice="other", address={"street": "1 Beach Rd", "city": "Miami", "state": "FL", "zip": "33139"}, saved=saved, me=me)
    assert "Miami" in p["line"] and p["choice"] == "other"


def test_products_read_off_the_page_show_at_once_and_compare_adds_stores():
    s = shopping.new_search("airpods pro")
    shopping.from_page(s["id"], [{"title": "AirPods Pro 2", "price": "$189.99", "store": "Amazon.com",
                                  "image": "data:image/jpeg;base64,AAAA", "url": "https://www.google.com/x", "sponsored": True}])
    r = next(x for x in shopping.searches() if x["id"] == s["id"])["results"][0]
    assert r["low"] == 189.99 and r["image"].startswith("data:image") and r["offers"][0]["store"] == "Amazon.com"
    shopping.save_offers(s["id"], 0, [{"store": "Walmart", "price": 179.0, "url": "https://walmart.com/a"},
                                      {"store": "Amazon", "price": 185.0}])
    r = next(x for x in shopping.searches() if x["id"] == s["id"])["results"][0]
    assert [o["store"] for o in r["offers"]] == ["Walmart", "Amazon"] and r["low"] == 179.0 and r["compared"]
    assert "tbm=shop" in shopping.google_url("airpods pro")


def test_guided_prompt_carries_the_needs_and_asks_for_three():
    s = shopping.new_search("headphones")
    p = shopping.guided_prompt(s, {"Style": "Earbuds", "Must have": "Noise cancelling", "Budget": "$100–200"})
    assert "Earbuds" in p and "Noise cancelling" in p and "3 best" in p and "cheapest" in p and "Don't buy" in p


def test_your_store_wins_when_its_close():
    shopping.save_stores(chosen=["amazon.com", "target.com"], member=["amazon.com"], only=False)
    s = shopping.new_search("mug")
    shopping.save_results(s["id"], [
        {"title": "Mug A", "offers": [{"store": "Walmart", "price": 20}, {"store": "Amazon.com", "price": 23}, {"store": "eBay", "price": 30}]},
        {"title": "Mug B", "offers": [{"store": "Walmart", "price": 20}, {"store": "Target", "price": 40}]}])
    r = next(x for x in shopping.searches() if x["id"] == s["id"])["results"]
    a, b = r[0]["offers"], r[1]["offers"]
    assert a[0]["store"] == "Amazon.com" and "member" in a[0]["pick_note"] and a[0]["pick_note"].startswith("$3.00 more than Walmart")
    assert b[0]["store"] == "Walmart" and r[0]["low"] == 20                    # too far: cheapest still wins
    shopping.save_stores(only=True)
    s2 = shopping.new_search("mug")
    shopping.save_results(s2["id"], [{"title": "Mug", "offers": [{"store": "Walmart", "price": 10}, {"store": "Target", "price": 40}]}])
    r2 = next(x for x in shopping.searches() if x["id"] == s2["id"])["results"][0]
    assert [o["store"] for o in r2["offers"]] == ["Target"]
    assert "My stores: Amazon (Prime member), Target" in shopping.stores_text() and "Only look at my stores" in shopping.stores_text()


def test_where_you_shop_steers_the_search_and_is_remembered():
    s = shopping.new_search("linen shirt")
    p = shopping.guided_prompt(s, {"Size": "M"}, {"mode": "site", "site": "https://www.uniqlo.com/us/en"})
    assert "Shop only on uniqlo.com" in p and "Google Shopping" not in p
    shopping.remember_where("clothes", {"mode": "site", "site": "uniqlo.com"})
    assert shopping.where_memory()["clothes"] == "uniqlo.com"
    p2 = shopping.guided_prompt(s, {}, {"mode": "mine"})
    assert "my stores only" in p2
    shopping.save_results(s["id"], [{"title": "Shirt", "offers": [{"store": "Uniqlo", "price": 39.9, "total": 45.1, "delivery": "Fri, Oct 24"}]}])
    o = next(x for x in shopping.searches() if x["id"] == s["id"])["results"][0]["offers"][0]
    assert o["total"] == 45.1 and o["delivery"] == "Fri, Oct 24"
