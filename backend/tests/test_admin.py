from tests.test_data import c   # sets up the app and test database first
from app import main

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
