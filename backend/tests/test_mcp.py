# Real Streamable HTTP: a live uvicorn server and the official MCP client.
import asyncio, socket, threading, time, httpx, pytest, uvicorn
from sqlalchemy import select
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client
from tests.test_data import token, add, preview, code, c
from tests.test_core import place
from app.main import app
from app.db import Session, Base, engine
from app.models import Restaurant, Dish, Order
from app import services as s
from scripts.import_dataset import run

@pytest.fixture(autouse=True)
def fixtures():
    Base.metadata.drop_all(engine); run()

def call(url, h, name=None, **args):
    async def go():
        async with streamablehttp_client(url, headers=h) as (r, w, _):
            async with ClientSession(r, w) as session:
                await session.initialize()
                if not name: return (await session.list_tools()).tools
                res = await session.call_tool(name, args)
                return res.content[0].text if res.isError else res.structuredContent
    return asyncio.run(go())

def test_auth_required(url):
    for h in ({}, {"Authorization": "Bearer nonsense"}):
        assert httpx.post(url, headers=h, json={}).status_code == 401

def test_exactly_eight_typed_tools(url):
    tools = call(url, token())
    assert {t.name for t in tools} == {"search_restaurants", "get_menu", "add_to_cart", "view_cart",
        "preview_order", "place_order", "track_order", "cancel_order"}
    assert all(t.inputSchema and t.outputSchema for t in tools)

def test_all_tools_and_isolation(url):
    a, b = token(), token()
    assert call(url, a, "search_restaurants")["result"]
    assert call(url, a, "get_menu", restaurant_id="R001")["dishes"][0]["dish_id"] == "D0001"
    assert call(url, a, "add_to_cart", dish_id="D0001")["total"] == 343
    assert call(url, b, "view_cart")["items"] == []
    cid = call(url, a, "preview_order")["confirmation_id"]
    assert "INVALID_CONFIRMATION" in call(url, b, "place_order", confirmation_id=cid)
    oid = call(url, a, "place_order", confirmation_id=cid)["order_id"]
    assert "INVALID_CONFIRMATION" in call(url, a, "place_order", confirmation_id=cid)
    assert call(url, a, "track_order", order_id=oid)["status"] == "PLACED"
    for tool in ("track_order", "cancel_order"):
        assert "NOT_FOUND" in call(url, b, tool, order_id=oid)
    assert call(url, a, "cancel_order", order_id=oid)["status"] == "CANCELLED"

def test_guardrails_through_mcp(url):
    with Session() as db:
        nonveg = db.scalar(select(Dish).join(Restaurant).where(Restaurant.is_open, Dish.veg_class == "nonveg"))
        dairy = next(d for d in db.scalars(select(Dish).join(Restaurant).where(Restaurant.is_open)) if "dairy" in d.allergens)
        closed = db.scalar(select(Dish).join(Restaurant).where(Restaurant.is_open.is_(False)))
    assert "DIET_VIOLATION" in call(url, token(diet="veg"), "add_to_cart", dish_id=nonveg.id)
    assert "ALLERGEN_VIOLATION" in call(url, token(allergens=["dairy"]), "add_to_cart", dish_id=dairy.id)
    assert "RESTAURANT_CLOSED" in call(url, token(), "add_to_cart", dish_id=closed.id)

def order():
    h = token(); add(h, "D0001")
    return h, place(h, preview(h).json()["confirmation_id"]).json()["order_id"]

def test_lifecycle_is_ordered_and_persisted():
    _, oid = order()
    with Session() as db:
        o = db.get(Order, oid)
        for i, status in enumerate(s.STATUSES):
            s.advance(db, o, o.created_at + i * s.STEP_SECONDS + 1)
            with Session() as other: assert other.get(Order, oid).status == status

def test_no_cancel_after_preparing():
    h, oid = order()
    with Session() as db:
        db.get(Order, oid).created_at -= 2 * s.STEP_SECONDS; db.commit()
    assert code(c.post(f"/api/orders/{oid}/cancel", headers=h)) == "NOT_CANCELLABLE"

def test_intent_5_budget_then_second_confirmation():
    # No open Pune restaurant sells Paneer Biryani, so use its priciest veg dish.
    h = token(diet="veg", city="Pune", budget=400)
    with Session() as db:
        dish = db.scalar(select(Dish).join(Restaurant).where(Restaurant.is_open,
            Restaurant.city == "Pune", Dish.veg_class == "veg").order_by(Dish.price.desc()))
    total = add(h, dish.id, 10).json()["total"]
    assert total > 2000
    assert code(preview(h)) == "BUDGET_EXCEEDED"              # profile budget still protects
    assert code(preview(h, max_total=400)) == "BUDGET_EXCEEDED"  # stated budget is hard
    p = preview(h, max_total=total).json()                     # user approved the spend
    first = place(h, p["confirmation_id"]).json()
    assert first["status"] == "CONFIRMATION_REQUIRED"          # asked again above 2000
    assert place(h, first["confirmation_id"]).json()["status"] == "PLACED"
