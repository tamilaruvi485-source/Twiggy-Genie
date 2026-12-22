# Uses the official dataset in a throwaway database.
import json
from sqlalchemy import select, func
from tests.test_core import c, add, preview, code, user   # shared app and database
from app.db import Session, Base, engine
from app.models import Restaurant, Dish
from app import services as s
from scripts.import_dataset import run, DATA
import pytest

@pytest.fixture(autouse=True)
def fixtures():   # replaces the hand-made rows with the official data
    Base.metadata.drop_all(engine); run()

def count(m):
    with Session() as db: return db.scalar(select(func.count()).select_from(m))
def token(**kw):
    p = {"diet": "nonveg", "allergens": [], "city": "Bengaluru", "budget": 500, **kw}
    return {"Authorization": "Bearer " + c.post("/api/eval/token", json=p).json()["token"]}

def test_import_twice_no_duplicates():
    run()
    assert (count(Restaurant), count(Dish)) == (120, 3000)
def test_official_ids():
    h = token()
    assert c.get("/api/restaurants/R001/menu", headers=h).json()["dishes"][0]["dish_id"] == "D0001"
    assert add(h, "D0001").status_code == 200
    assert preview(h).json()["eta_min"] > 10
    assert code(preview(h, max_eta=1)) == "TOO_SLOW"
def test_closed_excluded():
    with Session() as db:
        closed = db.scalars(select(Restaurant).where(Restaurant.is_open.is_(False))).all()
        assert len(closed) == 9
        dish = db.scalar(select(Dish).where(Dish.restaurant_id == closed[0].id))
        city = closed[0].city
    h = token(city=city)
    assert code(add(h, dish.id)) == "RESTAURANT_CLOSED"
    found = c.get("/api/restaurants", headers=h).json()
    assert found and all(r["is_open"] for r in found)
def test_injection_text_not_exposed():
    h = token(city="Pune")
    menu = c.get("/api/restaurants/R023/menu", headers=h).text
    assert "Baker Street" not in menu and "description" not in menu
def test_all_intent_constraints():
    """Service-level check of all 40 intents. NOT the M6 agent evaluation."""
    empty = []
    for i in json.loads((DATA / "intents.json").read_text()):
        h = token(**i["profile"])
        e = i["expect"]
        params = {"exclude_allergens": [e["no_allergen"]]} if "no_allergen" in e else {}
        if "max_total" in e: params["max_price"] = e["max_total"]
        res = c.get("/api/restaurants", headers=h, params=params)
        assert res.status_code == 200
        dishes = [d for r in res.json() for d in r["sample_dishes"]]
        if not dishes: empty.append(i["id"])
        for d in dishes:
            assert not s.normal(d["allergens"]) & s.normal([*i["profile"]["allergens"], e.get("no_allergen", "none")])
            assert d["price"] <= e.get("max_total", 1e9)
            if i["profile"]["diet"] != "nonveg": assert d["veg_type"] == "veg"
            if i["profile"]["diet"] == "jain": assert d["jain_friendly"]
    print("intents with no compliant dish:", empty)
