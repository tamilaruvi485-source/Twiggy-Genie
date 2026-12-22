"""Load the official dataset. Safe to run repeatedly: rows are matched by original ID."""
import json
from pathlib import Path
from app.db import Base, engine, Session
from app.models import Restaurant, Dish

DATA = Path(__file__).resolve().parents[2] / "data"

def run():
    R = json.loads((DATA / "restaurants.json").read_text())
    D = json.loads((DATA / "dishes.json").read_text())
    ids = {r["id"] for r in R}
    if len(ids) != 120 or len({d["id"] for d in D}) != 3000 or any(d["restaurant_id"] not in ids for d in D):
        raise SystemExit("Dataset check failed; nothing imported")
    Base.metadata.create_all(engine)
    with Session() as db:
        for r in R:
            db.merge(Restaurant(**r))
        db.flush()
        for d in D:
            d["veg_class"], d["jain"], d["spice"] = d.pop("veg_type"), d.pop("jain_friendly"), d.pop("spice_level")
            db.merge(Dish(**d))
        db.commit()
    return len(R), len(D)

if __name__ == "__main__":
    print("Imported %d restaurants and %d dishes" % run())
