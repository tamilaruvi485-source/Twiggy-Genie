# Twiggy Genie
Order food from any AI assistant over MCP. 

**Problem:** order food from any AI assistant within diet, allergy, budget and delivery limits, never without confirmation.
**Stack:** React + Vite, FastAPI, SQLAlchemy, PostgreSQL (SQLite locally), MCP Python SDK 1.x, Gemini. See ARCHITECTURE.md.

## Setup
    cp .env.example .env          # reference only; export the values in your shell
    cd backend && pip install -r requirements.txt
    export JWT_SECRET=$(openssl rand -hex 32)
    python -m scripts.import_dataset
    uvicorn app.main:app --port 8000
    # second terminal
    cd frontend && npm install && npm run dev

On Codespaces, make port 8000 public, set VITE_API_URL to its URL and FRONTEND_ORIGIN to the port 5173 URL.

## Tests and evaluation
    cd backend && python -m pytest -q
    TEST_DATABASE_URL=postgresql://... python -m pytest -q   # use an EMPTY database: tests drop all tables
    python -m scripts.evaluate 40                            # server running, GEMINI_API_KEY set; writes EVALUATION.md

## Deploy
1. Neon: create a database and copy its connection string.
2. Render: New > Blueprint > this repo (render.yaml). Set DATABASE_URL, GEMINI_API_KEY, FRONTEND_ORIGIN.
3. Vercel: import the repo, root directory `frontend`, set VITE_API_URL to the Render URL.
4. Put the Vercel URL in Render's FRONTEND_ORIGIN and redeploy.
5. Sign up a dummy test account (demo@example.com) and list its password here.
6. Until 31 January 2027, ping /health with an uptime monitor (free hosts sleep) and check free-tier limits.

## MCP server
URL: `http://localhost:8000/mcp` (deployed: `https://YOUR-BACKEND/mcp`), Streamable HTTP, header `Authorization: Bearer TOKEN`.

Start the API (see above), then get a token:

    curl -s localhost:8000/api/eval/token -H 'content-type: application/json' -d '{"diet":"veg","allergens":[],"city":"Bengaluru","budget":500}'

MCP Inspector, from a terminal:

    npx -y @modelcontextprotocol/inspector@0.16.8 --cli http://localhost:8000/mcp --transport http --header "Authorization: Bearer TOKEN" --method tools/list

Call a tool with `--method tools/call --tool-name get_menu --tool-arg restaurant_id=R001`.
Test in order: search_restaurants, get_menu, add_to_cart (dish_id=D0001), view_cart, preview_order, place_order (confirmation_id), track_order (order_id), cancel_order (order_id).

Cursor `mcp.json` (not yet verified):

    {"mcpServers": {"twiggy": {"url": "https://YOUR-BACKEND/mcp", "headers": {"Authorization": "Bearer TOKEN"}}}}

Verified: all eight tools with MCP Inspector CLI 0.16.8 against a local server. Not yet verified: deployed URL, Cursor, Claude Desktop.

## Orders
PLACED > ACCEPTED > PREPARING > OUT_FOR_DELIVERY > DELIVERED, one step per SIM_STEP_SECONDS (default 60).
Cancellation: only your own order, only while PLACED or ACCEPTED.

## Budget policy
The profile budget blocks previews by default. After the user approves a higher spend, preview_order with max_total allows it. A budget the user stated, passed as max_total, is a hard limit for that preview. Above Rs 2000 a second confirmation is still required.

## Genie chat (POST /api/chat/stream streams it)
POST /api/chat {"message": "..."} with a bearer token returns reply, tool_calls, preview, order, awaiting_confirmation (and error). DELETE /api/chat starts a new chat.
Genie reaches data only through /mcp. place_order is hidden from the LLM: code calls it only when the next message after a preview is "yes" or "confirm". Order previews and results are written by code. Set GEMINI_API_KEY.

## Status
Verified locally: 43 tests on SQLite and PostgreSQL 16 (LLM mocked); frontend build; phone-width browser run of signup, profile, menu, cart, order, cancel, logout.
Not verified: live Gemini, live evaluation (no results yet), deployment, Cursor, Claude Desktop.

## AI usage log
Claude generated the code, tests and documents. Record your own checks and fixes here.
