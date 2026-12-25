import asyncio, json, logging, os, re, time
from collections import Counter
from datetime import datetime, timedelta, timezone
from contextlib import asynccontextmanager
from typing import Literal
import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from fastapi import FastAPI, Depends, Header, Query
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select, func
from .db import Base, engine, Session
from .models import User, Order, ChatState, Restaurant, Dish, LoginEvent
from . import agent, services as s
from .mcp_server import build

SECRET = os.environ["JWT_SECRET"]
if len(SECRET) < 32:
    raise RuntimeError("JWT_SECRET must be at least 32 characters")
hasher = PasswordHasher()
Base.metadata.create_all(engine)
app = FastAPI(title="Twiggy Genie")
Diet = Literal["veg", "jain", "eggetarian", "nonveg"]

class Credentials(BaseModel):
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    password: str = Field(min_length=8, max_length=128)
class EvalProfile(BaseModel):
    diet: Diet
    allergens: list[str]
    city: str = Field(min_length=1)
    budget: float = Field(gt=0)
class Item(BaseModel):
    model_config = ConfigDict(coerce_numbers_to_str=True)
    dish_id: str
    quantity: int = Field(ge=0, le=100)
    exclude_allergens: list[str] = []
class Preview(BaseModel):
    exclude_allergens: list[str] = []
    max_total: float | None = Field(default=None, gt=0)
    max_eta: int | None = Field(default=None, gt=0)
class Place(BaseModel):
    confirmation_id: str

@app.exception_handler(s.Rejected)
def rejected(_, e):
    return JSONResponse({"error": {"code": e.code, "message": e.message}}, e.status)

def get_db():
    with Session() as db:
        yield db

def current_user(authorization: str = Header(""), db=Depends(get_db)):
    try:
        data = jwt.decode(authorization.removeprefix("Bearer "), SECRET, algorithms=["HS256"],
                          options={"require": ["exp", "sub"]})
        user = db.get(User, int(data["sub"]))
        assert user and data["v"] == user.token_version
    except (jwt.PyJWTError, AssertionError, KeyError, ValueError):
        raise s.Rejected("UNAUTHORIZED", "Invalid or expired token", 401)
    return user

def token(user):
    return {"token": jwt.encode({"sub": str(user.id), "v": user.token_version,
            "exp": int(time.time()) + 30 * 86400}, SECRET, algorithm="HS256")}

def save(db, user):
    db.add(user); db.commit()
    return token(user)

def record(db, user, kind):
    """Keep one row per signup or login so the admin page can count daily use."""
    db.add(LoginEvent(user_id=user.id, kind=kind, at=time.time())); db.commit()

ADMIN_EMAIL = os.getenv("ADMIN_EMAIL", "").strip().lower()
IST = timezone(timedelta(hours=5, minutes=30))

def is_admin(user):
    return bool(ADMIN_EMAIL) and (user.email or "") == ADMIN_EMAIL

def admin_user(user=Depends(current_user)):
    if not is_admin(user):
        raise s.Rejected("FORBIDDEN", "Admins only", 403)
    return user

@app.get("/health")
def health(): return {"status": "ok"}

@app.post("/api/auth/register")
def register(body: Credentials, db=Depends(get_db)):
    email = body.email.lower()
    if db.scalar(select(User).where(User.email == email)):
        raise s.Rejected("EMAIL_TAKEN", "Email already registered")
    user = User(email=email, password_hash=hasher.hash(body.password))
    out = save(db, user)
    record(db, user, "signup")
    return out

@app.post("/api/auth/login")
def login(body: Credentials, db=Depends(get_db)):
    user = db.scalar(select(User).where(User.email == body.email.lower()))
    try:
        hasher.verify(user.password_hash if user else "", body.password)
    except (VerificationError, ValueError):
        raise s.Rejected("BAD_LOGIN", "Wrong email or password", 401)
    record(db, user, "login")
    return token(user)

@app.post("/api/auth/logout")
def logout(user=Depends(current_user), db=Depends(get_db)):
    user.token_version += 1; db.commit()
    return {"ok": True}

@app.post("/api/eval/token")
def eval_token(body: EvalProfile, db=Depends(get_db)):
    return save(db, User(**body.model_dump(), address=f"{body.city} (default)"))

@app.get("/api/cart")
def cart(user=Depends(current_user), db=Depends(get_db)):
    return s.view_cart(db, user)

@app.post("/api/cart/items")
def add(body: Item, user=Depends(current_user), db=Depends(get_db)):
    return s.add_to_cart(db, user, body.dish_id, body.quantity, body.exclude_allergens)

@app.post("/api/orders/preview")
def preview(body: Preview, user=Depends(current_user), db=Depends(get_db)):
    return s.preview_order(db, user, body.exclude_allergens, body.max_total, body.max_eta)

@app.post("/api/orders")
def place(body: Place, user=Depends(current_user), db=Depends(get_db)):
    return s.place_order(db, user, body.confirmation_id)

@app.get("/api/restaurants")
def restaurants(query: str | None = None, cuisine: str | None = None, diet: Diet | None = None,
                max_price: float | None = None, min_rating: float | None = None,
                max_eta: int | None = None, spice: int | None = None,
                exclude_allergens: list[str] = Query([]),
                user=Depends(current_user), db=Depends(get_db)):
    return s.search_restaurants(db, user, query, cuisine, diet, max_price, min_rating,
                                max_eta, exclude_allergens, spice)

@app.get("/api/restaurants/{restaurant_id}/menu")
def menu(restaurant_id: str, max_price: float | None = None, spice: int | None = None,
         exclude_allergens: list[str] = Query([]),
         user=Depends(current_user), db=Depends(get_db)):
    return s.get_menu(db, user, restaurant_id, max_price, spice, exclude_allergens)

@app.get("/api/orders/{order_id}")
def track(order_id: int, user=Depends(current_user), db=Depends(get_db)):
    return s.track_order(db, user, order_id)

@app.post("/api/orders/{order_id}/cancel")
def cancel(order_id: int, user=Depends(current_user), db=Depends(get_db)):
    return s.cancel_order(db, user, order_id)

# ---- MCP at /mcp, plus the background order simulator ----
mcp = build(current_user)
mcp_app = mcp.streamable_http_app()

def tick():
    with Session() as db:
        s.simulate(db)

async def simulator():
    while True:
        await asyncio.sleep(5)
        try:
            await asyncio.to_thread(tick)
        except Exception:
            logging.exception("order simulator failed")

@asynccontextmanager
async def lifespan(_):
    async with mcp.session_manager.run():
        seeding = asyncio.create_task(asyncio.to_thread(seed_if_empty))
        task = asyncio.create_task(simulator())
        yield
        task.cancel()

def seed_if_empty():
    """Load the official dataset on first start when the database has no restaurants."""
    try:
        with Session() as db:
            empty = db.scalar(select(Restaurant.id).limit(1)) is None
        if empty:
            from scripts.import_dataset import run
            logging.info("Seeded %d restaurants and %d dishes", *run())
    except Exception:
        logging.exception("dataset seeding failed")

app.router.lifespan_context = lifespan

@app.middleware("http")
async def mcp_auth(request, call_next):
    if request.url.path.rstrip("/") == "/mcp":
        try:
            with Session() as db:
                current_user(request.headers.get("authorization", ""), db)
        except s.Rejected:
            return JSONResponse({"error": {"code": "UNAUTHORIZED", "message": "Bearer token required"}},
                                401, headers={"WWW-Authenticate": "Bearer"})
    return await call_next(request)

class Message(BaseModel):
    message: str = Field(min_length=1, max_length=1000)

@app.post("/api/chat")
async def chat(body: Message, authorization: str = Header(""), user=Depends(current_user)):
    try:
        return await agent.chat(user.id, authorization, body.message)
    except Exception:
        logging.exception("chat failed")
        raise s.Rejected("CHAT_UNAVAILABLE", "Genie could not reach the ordering service", 503)

@app.delete("/api/chat")
def reset_chat(user=Depends(current_user)):
    agent.reset(user.id)
    return {"ok": True}

class Profile(BaseModel):
    diet: Diet
    allergens: list[str] = Field(max_length=20)
    city: str = Field(min_length=1, max_length=60)
    address: str = Field(max_length=300)
    budget: float = Field(gt=0, le=100000)

def profile_of(u):
    return {"email": u.email, **{k: getattr(u, k) for k in Profile.model_fields}}

@app.get("/api/me")
def me(user=Depends(current_user)):
    """Who is logged in: display name (taken from the email), role and profile details."""
    local = (user.email or "").split("@")[0]
    name = re.sub(r"[._\-\d]+", " ", local).strip().title() or local or "Guest"
    return {**profile_of(user), "name": name, "role": "admin" if is_admin(user) else "user"}

@app.get("/api/admin/me")
def admin_me(user=Depends(current_user)):
    return {"is_admin": is_admin(user)}

@app.get("/api/admin/stats")
def admin_stats(admin=Depends(admin_user), db=Depends(get_db)):
    now = datetime.now(IST); today = now.date()
    days = [today - timedelta(days=i) for i in range(6, -1, -1)]
    def day(ts): return datetime.fromtimestamp(ts, IST).date()
    since = datetime(days[0].year, days[0].month, days[0].day, tzinfo=IST).timestamp()
    events = db.execute(select(LoginEvent.user_id, LoginEvent.kind, LoginEvent.at).where(LoginEvent.at >= since)).all()
    orders = [tuple(r) for r in db.execute(select(Order.id, Order.user_id, Order.status, Order.total,
                                                  Order.created_at, Order.items).order_by(Order.id.desc())).all()]
    users = [tuple(r) for r in db.execute(select(User.diet, User.city).where(User.email.is_not(None))).all()]
    dish_ids = {i["dish_id"] for o in orders for i in o[5]}
    info = {}
    if dish_ids:
        rows = db.execute(select(Dish.id, Restaurant.name, Restaurant.city, Restaurant.cuisine)
                          .join(Restaurant, Restaurant.id == Dish.restaurant_id).where(Dish.id.in_(dish_ids))).all()
        info = {r[0]: (r[1], r[2], r[3]) for r in rows}
    base = lambda n: re.sub(r"\s*\((?:Combo|Large|Regular|Special)\)$", "", n)
    dishes, places, cities, cuisines, hours = Counter(), Counter(), Counter(), Counter(), [0] * 24
    for _, _, status, _, ts, items in orders:
        hours[datetime.fromtimestamp(ts, IST).hour] += 1
        if status == "CANCELLED":
            continue
        seen_places, seen_cities = set(), set()
        for i in items:
            dishes[base(i["name"])] += i["quantity"]
            name, city, cuisine = info.get(i["dish_id"], (None, None, None))
            if cuisine: cuisines[cuisine] += i["quantity"]
            if name: seen_places.add(name)
            if city: seen_cities.add(city)
        places.update(seen_places); cities.update(seen_cities)
    paid = [o for o in orders if o[2] != "CANCELLED"]
    revenue = round(sum(o[3] for o in paid), 2)
    per_user = Counter(o[1] for o in paid)
    def top(counter, n=None): return [{"name": k, "value": v} for k, v in counter.most_common(n)]
    def count(kind, d): return sum(1 for e in events if e[1] == kind and day(e[2]) == d)
    active = lambda ds: len({e[0] for e in events if day(e[2]) in ds})
    return {
        "total_users": len(users),
        "today": {"logins": count("login", today), "signups": count("signup", today),
                  "active_users": active({today}), "orders": sum(1 for o in orders if day(o[4]) == today)},
        "active_users_7d": active(set(days)),
        "orders": {"total": len(orders), "revenue": revenue, "by_status": dict(Counter(o[2] for o in orders)),
                   "live": sum(1 for o in orders if o[2] not in ("DELIVERED", "CANCELLED")),
                   "avg_value": round(revenue / len(paid), 2) if paid else 0,
                   "cancel_rate": round(100 * (len(orders) - len(paid)) / len(orders), 1) if orders else 0,
                   "repeat_customers": sum(1 for v in per_user.values() if v >= 2)},
        "daily": [{"date": d.strftime("%d %b"), "logins": count("login", d), "signups": count("signup", d),
                   "orders": sum(1 for o in orders if day(o[4]) == d),
                   "revenue": round(sum(o[3] for o in paid if day(o[4]) == d), 2)} for d in days],
        "top_dishes": top(dishes, 5), "top_restaurants": top(places, 5), "by_city": top(cities),
        "by_cuisine": top(cuisines), "by_hour": hours,
        "users_by_diet": top(Counter(u[0] for u in users)), "users_by_city": top(Counter(u[1] or "Not set" for u in users)),
        "recent_orders": [{"order_id": o[0], "status": o[2], "total": o[3], "time": datetime.fromtimestamp(o[4], IST).strftime("%d %b, %I:%M %p"),
                           "items": ", ".join(f"{i['quantity']} × {i['name']}" for i in o[5])[:70]} for o in orders[:8]],
    }

@app.get("/api/profile")
def get_profile(user=Depends(current_user)):
    return profile_of(user)

@app.put("/api/profile")
def put_profile(body: Profile, user=Depends(current_user), db=Depends(get_db)):
    for k, v in body.model_dump().items():
        setattr(user, k, v)
    db.commit()
    return profile_of(user)

@app.get("/api/orders")
def history(user=Depends(current_user), db=Depends(get_db)):
    ids = db.scalars(select(Order.id).where(Order.user_id == user.id).order_by(Order.id.desc())).all()
    return [s.track_order(db, user, i) for i in ids]

@app.get("/api/chat")
def chat_history(user=Depends(current_user), db=Depends(get_db)):
    row = db.get(ChatState, user.id)
    return [{"role": m["role"], "content": m["content"]} for m in (row.data.get("history", []) if row else [])
            if m["role"] in ("user", "assistant") and m.get("content") and not m.get("tool_calls")]

@app.post("/api/chat/stream")
async def chat_stream(body: Message, authorization: str = Header(""), user=Depends(current_user)):
    """SSE: tool calls as they happen, then the checked reply in pieces."""
    queue = asyncio.Queue()
    async def work():
        try:
            out = await agent.chat(user.id, authorization, body.message, queue.put_nowait)
            for word in out["reply"].split(" "):
                queue.put_nowait({"type": "text", "text": word + " "})
            queue.put_nowait({"type": "done", **out})
        except Exception:
            logging.exception("chat failed")
            queue.put_nowait({"type": "error", "message": "Genie is unavailable"})
    async def events():
        task = asyncio.create_task(work())
        while True:
            event = await queue.get()
            yield f"data: {json.dumps(event)}\n\n"
            if event["type"] in ("done", "error"):
                break
        await task
    return StreamingResponse(events(), media_type="text/event-stream")

app.add_middleware(CORSMiddleware, allow_methods=["*"], allow_headers=["Authorization", "Content-Type"],
    allow_origins=[o.strip().rstrip("/") for o in os.getenv("FRONTEND_ORIGIN", "http://localhost:5173").split(",")])

app.mount("/", mcp_app)  # last, so REST routes match first
