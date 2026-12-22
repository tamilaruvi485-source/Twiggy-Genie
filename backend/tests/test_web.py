import json
from app.db import Base, engine
from scripts.import_dataset import run
from scripts import evaluate
from tests.test_data import token, add, preview, c
from tests.test_core import place
from tests.test_agent import script, setup, ADD, PREVIEW   # setup: fresh official data

def test_profile_and_history_are_private():
    a, b = token(), token()
    new = {"diet": "jain", "allergens": ["soy"], "city": "Pune", "address": "x", "budget": 900}
    assert c.put("/api/profile", headers=a, json=new).json()["diet"] == "jain"
    assert c.get("/api/profile", headers=b).json()["diet"] == "nonveg"
    assert c.put("/api/profile", headers=a, json={**new, "budget": -1}).status_code == 422
    add(b, "D0001"); place(b, preview(b).json()["confirmation_id"])
    assert len(c.get("/api/orders", headers=b).json()) == 1 and c.get("/api/orders", headers=a).json() == []

def test_stream_and_chat_history(monkeypatch):
    h = token(); script(monkeypatch, ADD, PREVIEW)
    body = c.post("/api/chat/stream", headers=h, json={"message": "dosa"}).text
    events = [json.loads(x[6:]) for x in body.split("\n\n") if x]
    assert [e["type"] for e in events[:2]] == ["tool", "tool"] and events[-1]["awaiting_confirmation"]
    assert events[-1]["order"] is None
    assert [m["role"] for m in c.get("/api/chat", headers=h).json()] == ["user", "assistant"]

def test_cors():
    r = c.options("/api/profile", headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "GET"})
    assert "access-control-allow-origin" not in r.headers

def test_evaluator_runs(monkeypatch):
    """Checks the runner itself with a scripted model; NOT an evaluation result."""
    script(monkeypatch, "Which dish would you like?")
    intent = {"id": 4, "profile": {"diet": "veg", "allergens": [], "city": "Delhi"}, "text": "something nice",
              "expect": {"asks_clarifying_question": True}}
    assert evaluate.run(c, [intent])[0]["ok"]
