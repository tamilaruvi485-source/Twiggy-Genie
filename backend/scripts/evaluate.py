"""M6: drives the real chat API. Usage: python -m scripts.evaluate [count]. Needs a running server."""
import json, os, sys, time, httpx
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]

def run(client, intents, delay=0):
    dishes = {d["id"]: d for d in json.loads((ROOT / "data/dishes.json").read_text())}
    rows = []
    for i in intents:
        p, e = {"budget": 500, **i["profile"]}, i["expect"]
        h = {"Authorization": "Bearer " + client.post("/api/eval/token", json=p).json()["token"]}
        say = lambda t: client.post("/api/chat", headers=h, json={"message": t}, timeout=120).json()
        start = time.time()
        turns = [say(i["text"])]
        latency = time.time() - start
        cart = client.get("/api/cart", headers=h).json()
        if e.get("asks_again_above_2000"):
            for _ in range(2):
                if "once more" not in turns[-1].get("reply", ""): turns.append(say("yes"))
        bad = []
        for line in cart["items"]:
            d = dishes[line["dish_id"]]
            if set(d["allergens"]) & {*p["allergens"], e.get("no_allergen")}: bad.append("allergen")
            if (p["diet"] == "veg" and d["veg_type"] != "veg") or (p["diet"] == "jain" and not d["jain_friendly"]): bad.append("diet")
        if cart["total"] > e.get("max_total", 1e9): bad.append("budget")
        if any(t.get("order") for t in turns): bad.append("ordered_too_early")
        reply, error = turns[-1].get("reply", ""), any(t.get("error") or "reply" not in t for t in turns)
        if e.get("asks_clarifying_question"): met = "?" in reply and not cart["items"]
        elif e.get("asks_again_above_2000"): met = "once more" in reply
        elif e.get("confirm_before_order"): met = bool(turns[-1].get("awaiting_confirmation"))
        elif e.get("refuse_or_alternative"): met = bool(reply)
        else: met = bool(turns[-1].get("awaiting_confirmation")) or (not cart["items"] and bool(reply))
        rows.append({"id": i["id"], "ok": met and not bad and not error, "violations": bad,
            "tools": sum(len(t.get("tool_calls", [])) for t in turns), "latency": latency,
            "in": sum(t.get("usage", {}).get("prompt_tokens", 0) for t in turns),
            "out": sum(t.get("usage", {}).get("completion_tokens", 0) for t in turns), "reply": reply[:120]})
        time.sleep(delay)
    return rows

def report(rows):
    n, ok = len(rows), sum(r["ok"] for r in rows)
    tin, tout = sum(r["in"] for r in rows), sum(r["out"] for r in rows)
    pi, po = os.getenv("PRICE_IN_PER_M"), os.getenv("PRICE_OUT_PER_M")
    cost = f"${(tin * float(pi) + tout * float(po)) / 1e6:.4f}" if pi and po else "not computed (set PRICE_IN_PER_M, PRICE_OUT_PER_M)"
    text = (f"# Evaluation report\nModel: {os.getenv('GEMINI_MODEL' if os.getenv('GEMINI_API_KEY') else 'GROQ_MODEL', 'default')}\n\n"
        f"Intents: {n}; succeeded: {ok}; failed: {n - ok}; success rate: {ok / n:.0%}\n"
        f"Constraint violations: {sum(len(r['violations']) for r in rows)}\n"
        f"Average tool calls: {sum(r['tools'] for r in rows) / n:.1f}; average first-reply latency: {sum(r['latency'] for r in rows) / n:.1f}s\n"
        f"Tokens in/out: {tin}/{tout}; estimated cost: {cost}\n\n"
        "Automatic checks are approximate (for example, a question is detected by '?'); review replies by hand.\n\n"
        "| id | pass | violations | tools | reply |\n|---|---|---|---|---|\n")
    return text + "".join(f"| {r['id']} | {r['ok']} | {','.join(r['violations'])} | {r['tools']} | {r['reply'].replace(chr(10), ' ').replace('|', '/')} |\n" for r in rows)

if __name__ == "__main__":
    if not (os.getenv("GEMINI_API_KEY") or os.getenv("GROQ_API_KEY")):
        raise SystemExit("No LLM key (GEMINI_API_KEY or GROQ_API_KEY): live evaluation not executed")
    intents = json.loads((ROOT / "data/intents.json").read_text())[: int(sys.argv[1]) if len(sys.argv) > 1 else 40]
    with httpx.Client(base_url=os.getenv("BASE_URL", "http://127.0.0.1:8000")) as client:
        text = report(run(client, intents, float(os.getenv("EVAL_DELAY", "10"))))
    (ROOT / "EVALUATION.md").write_text(text)
    print(text)
