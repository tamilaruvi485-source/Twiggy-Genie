from tests.test_data import c, token   # sets up the app and test database first
from app import main
from tests.test_agent import setup   # noqa: F401  (fixture: fresh official data)

def signup(email):
    r = c.post("/api/auth/register", json={"email": email, "password": "Passw0rd!x"})
    return {"Authorization": "Bearer " + r.json()["token"]}

def test_admin_stats_only_for_admin(monkeypatch):
    monkeypatch.setattr(main, "ADMIN_EMAIL", "boss@example.com")
    boss, user = signup("boss@example.com"), signup("user1@example.com")
    c.post("/api/auth/login", json={"email": "user1@example.com", "password": "Passw0rd!x"})
    assert c.get("/api/admin/me", headers=user).json() == {"is_admin": False}
    assert c.get("/api/admin/me", headers=boss).json() == {"is_admin": True}
    assert c.get("/api/admin/stats", headers=user).status_code == 403
    assert c.get("/api/admin/stats").status_code == 401
    stats = c.get("/api/admin/stats", headers=boss).json()
    assert stats["total_users"] >= 2 and stats["today"]["signups"] >= 2 and stats["today"]["logins"] >= 1
    assert stats["active_users_7d"] >= 2 and len(stats["daily"]) == 7

def test_admin_disabled_without_env(monkeypatch):
    monkeypatch.setattr(main, "ADMIN_EMAIL", "")
    assert c.get("/api/admin/stats", headers=signup("nobody@example.com")).status_code == 403

def test_admin_charts_data(monkeypatch):
    from tests.test_data import add, preview
    from tests.test_core import place
    monkeypatch.setattr(main, "ADMIN_EMAIL", "boss2@example.com")
    boss, buyer = signup("boss2@example.com"), token()
    add(buyer, "D0001"); place(buyer, preview(buyer).json()["confirmation_id"])
    st = c.get("/api/admin/stats", headers=boss).json()
    assert st["orders"]["total"] >= 1 and st["orders"]["revenue"] > 0 and st["orders"]["live"] >= 1
    assert st["top_dishes"] and st["top_restaurants"] and st["by_city"] and st["by_cuisine"]
    assert len(st["by_hour"]) == 24 and sum(st["by_hour"]) >= 1
    assert st["recent_orders"][0]["items"] and st["users_by_diet"]
    assert all(set(d) == {"date", "logins", "signups", "orders", "revenue"} for d in st["daily"])

def test_me_shows_name_role_and_details(monkeypatch):
    monkeypatch.setattr(main, "ADMIN_EMAIL", "chief.cook@example.com")
    boss, user = signup("chief.cook@example.com"), signup("priya_s99@example.com")
    b, u = c.get("/api/me", headers=boss).json(), c.get("/api/me", headers=user).json()
    assert (b["role"], b["name"], b["email"]) == ("admin", "Chief Cook", "chief.cook@example.com")
    assert (u["role"], u["name"]) == ("user", "Priya S")
    assert {"city", "diet", "budget", "allergens", "address"} <= set(u)
    assert c.get("/api/me").status_code == 401
    guest = c.get("/api/me", headers=token()).json()           # evaluation tokens have no email
    assert guest["role"] == "user" and guest["name"] == "Guest"

def test_normal_user_cannot_use_admin_api(monkeypatch):
    monkeypatch.setattr(main, "ADMIN_EMAIL", "owner@example.com")
    user = signup("plain@example.com")
    assert c.get("/api/admin/stats", headers=user).status_code == 403
    assert c.get("/api/admin/me", headers=user).json()["is_admin"] is False
