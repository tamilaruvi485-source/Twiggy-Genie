"""All ordering rules. REST (and later MCP and the agent) must call these."""
import hashlib, json, os, secrets, time
from math import radians, sin, cos, asin, sqrt, ceil
from sqlalchemy import select, update, delete, func
from .models import User, Restaurant, Dish, CartItem, Confirmation, Order

HIGH_VALUE, TTL = 2000, 300

class Rejected(Exception):
    def __init__(self, code, message, status=409):
        self.code, self.message, self.status = code, message, status

def normal(items):
    out = set()
    for a in items or []:
        a = a.strip().lower().rstrip("s")
        out.add("peanut" if a == "groundnut" else a)
    return out

def check_dish(db, user, dish):
    place = db.get(Restaurant, dish.restaurant_id)
    if not place.is_open:
        raise Rejected("RESTAURANT_CLOSED", "This restaurant is closed")
    allowed = {"veg": dish.veg_class == "veg",
               "jain": dish.veg_class == "veg" and dish.jain,
               "eggetarian": dish.veg_class in ("veg", "egg"),
               "nonveg": True}[user.diet]
    if not allowed:
        raise Rejected("DIET_VIOLATION", f"{dish.name} is not {user.diet}")
    avoid = normal(user.allergens) | normal(user.extra_allergens)
    if avoid and (dish.allergens is None or avoid & normal(dish.allergens)):
        raise Rejected("ALLERGEN_VIOLATION", f"{dish.name} may contain an excluded allergen")

def lines(db, user):
    rows = db.scalars(select(CartItem).where(CartItem.user_id == user.id)
                      .order_by(CartItem.dish_id))
    return [(db.get(Dish, r.dish_id), r.quantity) for r in rows]

def view_cart(db, user):
    items = [{"dish_id": d.id, "name": d.name, "price": d.price, "quantity": q}
             for d, q in lines(db, user)]
    return {"items": items, "total": round(sum(i["price"] * i["quantity"] for i in items), 2)}

def add_to_cart(db, user, dish_id, quantity, exclude=()):
    user.extra_allergens = sorted(normal(user.extra_allergens) | normal(exclude))
    item = db.get(CartItem, (user.id, dish_id))
    if quantity == 0:
        if item: db.delete(item)
    else:
        dish = db.get(Dish, dish_id)
        if not dish:
            raise Rejected("NOT_FOUND", "Dish not found", 404)
        check_dish(db, user, dish)
        if any(d.restaurant_id != dish.restaurant_id for d, _ in lines(db, user)):
            raise Rejected("ONE_RESTAURANT", "Empty the cart before changing restaurant")
        if item: item.quantity = quantity
        else: db.add(CartItem(user_id=user.id, dish_id=dish_id, quantity=quantity))
    user.cart_version += 1
    db.commit()
    return view_cart(db, user)

def validated(db, user, cap=None):
    """Re-check every rule and fingerprint exactly what the user will buy."""
    cart = lines(db, user)
    if not cart:
        raise Rejected("EMPTY_CART", "Cart is empty")
    for dish, _ in cart:
        check_dish(db, user, dish)
    view = view_cart(db, user)
    if cap is not None and view["total"] > cap:
        raise Rejected("BUDGET_EXCEEDED", f"Total {view['total']} exceeds budget {cap}")
    state = [view, user.cart_version, user.address, user.diet,
             sorted(normal(user.allergens)), user.extra_allergens]
    return view, hashlib.sha256(json.dumps(state).encode()).hexdigest()

def issue(db, user, snapshot, stage):
    db.execute(update(Confirmation).where(Confirmation.user_id == user.id).values(used=True))
    c = Confirmation(id=secrets.token_urlsafe(24), user_id=user.id, snapshot=snapshot,
                     stage=stage, expires_at=time.time() + TTL)
    db.add(c); db.commit()
    return c.id

def preview_order(db, user, exclude=(), max_total=None, max_eta=None):
    user.extra_allergens = sorted(normal(user.extra_allergens) | normal(exclude))
    view, snap = validated(db, user, user.budget if max_total is None else max_total)
    dishes = [d for d, _ in lines(db, user)]
    minutes = eta(db, user, db.get(Restaurant, dishes[0].restaurant_id),
                  max(d.prep_minutes for d in dishes))
    if max_eta is not None and (minutes is None or minutes > max_eta):
        raise Rejected("TOO_SLOW", f"Estimated {minutes} minutes exceeds {max_eta}")
    return {**view, "eta_min": minutes, "confirmation_id": issue(db, user, snap, 1), "expires_in": TTL,
            "needs_second_confirmation": view["total"] > HIGH_VALUE}

def place_order(db, user, confirmation_id):
    c = db.get(Confirmation, confirmation_id)
    if not c or c.user_id != user.id or c.used or c.expires_at < time.time():
        raise Rejected("INVALID_CONFIRMATION", "Preview the order again")
    view, snap = validated(db, user)
    if snap != c.snapshot:
        raise Rejected("STALE_CONFIRMATION", "Something changed; preview again")
    # Conditional update: only one of two simultaneous requests can win.
    won = db.execute(update(Confirmation).where(
        Confirmation.id == c.id, Confirmation.used.is_(False)).values(used=True))
    if won.rowcount != 1:
        raise Rejected("INVALID_CONFIRMATION", "Already used")
    if view["total"] > HIGH_VALUE and c.stage == 1:
        return {"status": "CONFIRMATION_REQUIRED", "total": view["total"],
                "confirmation_id": issue(db, user, snap, 2)}
    order = Order(user_id=user.id, confirmation_id=c.id, items=view["items"],
                  total=view["total"], created_at=time.time())
    db.add(order)
    db.execute(delete(CartItem).where(CartItem.user_id == user.id))
    user.extra_allergens = []
    db.commit()
    return {"status": "PLACED", "order_id": order.id, "total": order.total}

SPEED_KMH = 20  # assumed delivery speed

def location(db, user):
    """Saved address coordinates, else the centre of the city's restaurants."""
    if user.lat is not None and user.lng is not None:
        return user.lat, user.lng
    lat, lng = db.execute(select(func.avg(Restaurant.lat), func.avg(Restaurant.lng))
        .where(func.lower(Restaurant.city) == user.city.lower())).one()
    return (lat, lng) if lat is not None else None

def eta(db, user, place, prep):
    here = location(db, user)
    if not here or place.lat is None:
        return None
    a, b, c, d = map(radians, (*here, place.lat, place.lng))
    h = sin((c - a) / 2) ** 2 + cos(a) * cos(c) * sin((d - b) / 2) ** 2
    return ceil(prep + 2 * 6371 * asin(sqrt(h)) / SPEED_KMH * 60)

def matching(db, user, dishes, max_price=None, spice=None, exclude=(), diet=None):
    """Only dishes this user may eat. Filters can tighten the profile, never loosen it."""
    out, avoid = [], normal(exclude)
    for d in dishes:
        fits = {None: True, "nonveg": True, "veg": d.veg_class == "veg",
                "jain": d.veg_class == "veg" and d.jain,
                "eggetarian": d.veg_class != "nonveg"}[diet]
        if not fits or (max_price is not None and d.price > max_price):
            continue
        if (spice is not None and d.spice < spice) or (avoid and (d.allergens is None or avoid & normal(d.allergens))):
            continue
        try:
            check_dish(db, user, d)
        except Rejected as e:
            if e.code != "RESTAURANT_CLOSED":
                continue
        out.append(d)
    return out

def dish_info(d):
    return {"dish_id": d.id, "name": d.name, "price": d.price, "veg_type": d.veg_class,
            "jain_friendly": d.jain, "spice_level": d.spice, "allergens": d.allergens,
            "prep_minutes": d.prep_minutes, "rating": d.rating}

def place_info(p, minutes):
    return {"restaurant_id": p.id, "name": p.name, "city": p.city, "cuisine": p.cuisine,
            "rating": p.rating, "is_open": p.is_open, "price_band": p.price_band, "eta_min": minutes}

def search_restaurants(db, user, query=None, cuisine=None, diet=None, max_price=None,
                       min_rating=None, max_eta=None, exclude=(), spice=None, limit=10):
    q = select(Restaurant).where(Restaurant.is_open, func.lower(Restaurant.city) == user.city.lower())
    if cuisine: q = q.where(func.lower(Restaurant.cuisine) == cuisine.lower())
    if min_rating is not None: q = q.where(Restaurant.rating >= min_rating)
    found = []
    for p in db.scalars(q.order_by(Restaurant.rating.desc(), Restaurant.id)).all():
        dishes = db.scalars(select(Dish).where(Dish.restaurant_id == p.id).order_by(Dish.id)).all()
        dishes = matching(db, user, dishes, max_price, spice, exclude, diet)
        if query and query.lower() not in p.name.lower():
            dishes = [d for d in dishes if query.lower() in d.name.lower()]
        if not dishes: continue
        minutes = eta(db, user, p, min(d.prep_minutes for d in dishes))
        if max_eta is not None and (minutes is None or minutes > max_eta): continue
        found.append({**place_info(p, minutes), "sample_dishes": [dish_info(d) for d in dishes[:3]]})
        if len(found) == limit: break
    return found

def get_menu(db, user, restaurant_id, max_price=None, spice=None, exclude=()):
    p = db.get(Restaurant, restaurant_id)
    if not p: raise Rejected("NOT_FOUND", "Restaurant not found", 404)
    dishes = db.scalars(select(Dish).where(Dish.restaurant_id == p.id).order_by(Dish.id)).all()
    return {**place_info(p, eta(db, user, p, 0)),
            "dishes": [{**dish_info(d), "eta_min": eta(db, user, p, d.prep_minutes)}
                       for d in matching(db, user, dishes, max_price, spice, exclude)]}

# ---- tracking, cancellation, simulator ----
STATUSES = ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"]
CANCELLABLE = ["PLACED", "ACCEPTED"]
STEP_SECONDS = float(os.getenv("SIM_STEP_SECONDS", "60"))

def advance(db, order, now=None):
    """Move forward one state at a time, based on age. Never revives a cancelled order."""
    if order.status in STATUSES:
        due = min(int(((now or time.time()) - order.created_at) // STEP_SECONDS), 4)
        for i in range(STATUSES.index(order.status), due):
            moved = db.execute(update(Order).where(Order.id == order.id, Order.status == STATUSES[i])
                               .values(status=STATUSES[i + 1]))
            if moved.rowcount != 1:
                break
        db.commit()
        db.refresh(order)

def simulate(db):
    for order in db.scalars(select(Order).where(Order.status.in_(STATUSES[:-1]))).all():
        advance(db, order)

def own_order(db, user, order_id):
    order = db.get(Order, order_id)
    if not order or order.user_id != user.id:
        raise Rejected("NOT_FOUND", "Order not found", 404)
    advance(db, order)
    return order

def track_order(db, user, order_id):
    o = own_order(db, user, order_id)
    return {"order_id": o.id, "status": o.status, "items": o.items, "total": o.total,
            "created_at": o.created_at, "can_cancel": o.status in CANCELLABLE}

def cancel_order(db, user, order_id):
    o = own_order(db, user, order_id)
    done = db.execute(update(Order).where(Order.id == o.id, Order.status.in_(CANCELLABLE))
                      .values(status="CANCELLED"))
    if done.rowcount != 1:
        db.rollback()
        raise Rejected("NOT_CANCELLABLE", f"Order is {o.status}; only PLACED or ACCEPTED can be cancelled")
    db.commit()
    db.refresh(o)
    return {"order_id": o.id, "status": o.status}
