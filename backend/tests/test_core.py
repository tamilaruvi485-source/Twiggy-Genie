# Rows below are TEST FIXTURES in a throwaway database, never the competition data.
import os, tempfile
os.environ["DATABASE_URL"] = os.getenv("TEST_DATABASE_URL") or f"sqlite:///{tempfile.mkdtemp()}/t.db"
os.environ["JWT_SECRET"] = "test-only-secret-0123456789-abcdefgh"
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.db import Session, Base, engine
from app.models import Restaurant, Dish, Confirmation
c = TestClient(app)

@pytest.fixture(autouse=True)
def fixtures():
    Base.metadata.drop_all(engine); Base.metadata.create_all(engine)
    with Session() as db:
        db.add_all([Restaurant(id=1, name="T1", city="X", is_open=True),
                    Restaurant(id=2, name="T2", city="X", is_open=False)])
        rows = [(1,1,100,"veg",[]), (2,1,100,"nonveg",[]), (3,1,100,"veg",["Peanuts"]),
                (4,2,100,"veg",[]), (5,1,1000,"veg",[]), (6,1,100,"veg",None)]
        db.add_all([Dish(id=i, restaurant_id=r, name=f"D{i}", price=p, veg_class=v,
                         jain=False, allergens=a) for i,r,p,v,a in rows])
        db.commit()

def user(diet="veg", allergens=(), budget=500):
    r = c.post("/api/eval/token", json={"diet": diet, "allergens": list(allergens),
                                        "city": "X", "budget": budget})
    assert r.status_code == 200 and list(r.json()) == ["token"]
    return {"Authorization": "Bearer " + r.json()["token"]}
def add(h, dish, q=1, **kw):
    return c.post("/api/cart/items", headers=h, json={"dish_id": dish, "quantity": q, **kw})
def preview(h, **kw): return c.post("/api/orders/preview", headers=h, json=kw)
def place(h, cid): return c.post("/api/orders", headers=h, json={"confirmation_id": cid})
def code(r): return r.json()["error"]["code"]

@pytest.mark.parametrize("diet", ["veg", "jain", "eggetarian", "nonveg"])
def test_eval_diets(diet): user(diet)
def test_register_login_logout():
    body = {"email": "a@example.com", "password": "password123"}
    assert c.post("/api/auth/register", json=body).status_code == 200
    h = {"Authorization": "Bearer " + c.post("/api/auth/login", json=body).json()["token"]}
    assert c.post("/api/auth/logout", headers=h).status_code == 200
    assert c.get("/api/cart", headers=h).status_code == 401
def test_no_token(): assert c.get("/api/cart").status_code == 401
def test_isolation():
    a, b = user(), user(); add(a, 1); add(b, 1)
    cid = preview(a).json()["confirmation_id"]
    assert code(place(b, cid)) == "INVALID_CONFIRMATION"
def test_diet(): assert code(add(user(), 2)) == "DIET_VIOLATION"
def test_allergen():
    assert code(add(user(allergens=["peanut"]), 3)) == "ALLERGEN_VIOLATION"
    assert code(add(user(allergens=["peanut"]), 6)) == "ALLERGEN_VIOLATION"
def test_requested_allergen():
    h = user(); add(h, 3)
    assert code(preview(h, exclude_allergens=["groundnut"])) == "ALLERGEN_VIOLATION"
def test_closed(): assert code(add(user(), 4)) == "RESTAURANT_CLOSED"
def test_budget():
    h = user(); add(h, 5)
    assert code(preview(h)) == "BUDGET_EXCEEDED"
def test_place_and_reuse():
    h = user(); add(h, 1); cid = preview(h).json()["confirmation_id"]
    assert place(h, cid).json()["status"] == "PLACED"
    assert code(place(h, cid)) == "INVALID_CONFIRMATION"
def test_stale_cart():
    h = user(); add(h, 1); cid = preview(h).json()["confirmation_id"]
    add(h, 1, 2)
    assert code(place(h, cid)) == "STALE_CONFIRMATION"
def test_expired():
    h = user(); add(h, 1); cid = preview(h).json()["confirmation_id"]
    with Session() as db:
        db.get(Confirmation, cid).expires_at = 0; db.commit()
    assert code(place(h, cid)) == "INVALID_CONFIRMATION"
def test_exactly_2000():
    h = user(budget=9000); add(h, 5, 2)
    assert place(h, preview(h).json()["confirmation_id"]).json()["status"] == "PLACED"
def test_above_2000():
    h = user(budget=9000); add(h, 5, 3)
    first = place(h, preview(h).json()["confirmation_id"]).json()
    assert first["status"] == "CONFIRMATION_REQUIRED"
    assert place(h, first["confirmation_id"]).json()["status"] == "PLACED"
