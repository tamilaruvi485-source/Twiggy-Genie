Twiggy Genie

Order food from any AI assistant over MCP, or from Twiggy's own web chat, within diet, allergy, budget and delivery limits, and never without confirmation.

Overview and features
Genie chat (English, Tanglish, Hinglish): search, add to cart, preview and order in plain language. Replies stream, and the tools Genie used are shown.
MCP server at /mcp with eight tools, usable from Cursor, Claude Desktop or any MCP client.
Safety in code, not prompts: diet, allergens, budget and closed restaurants are enforced by the backend. Orders need an explicit confirmation.
Web app: sign up and log in, profile, restaurants with dish pictures, menus, cart, orders with live status, order cancellation.
User dashboard: orders placed, total spent, active orders, cart size and the latest order.
Admin dashboard: users, daily usage, orders and revenue charts (see below).
Official dataset: 120 restaurants in 6 cities and 3,000 dishes, loaded automatically on first start.
User and admin roles
	Customer	Admin
Lands on after login	User dashboard (#dashboard)	Admin dashboard (#admin)
Chat, restaurants, cart, orders, profile	Yes	Yes
/api/admin/*	403	Allowed

The admin is the account whose email equals the ADMIN_EMAIL environment variable. Everyone else is a customer. There is no way to become admin from the app.

Admin dashboard

Refreshes every 15 seconds. Days and hours are in IST.

KPIs: total users, active today, logins today, sign-ups today, active in 7 days, orders today, live orders, total orders, revenue, average order value, cancel rate, repeat customers.
Charts: 7-day line chart (logins, sign-ups, orders), orders by status (donut), top 5 dishes, top restaurants, orders by city, orders by cuisine, users by diet, peak hours, recent orders table.
Data: logins and sign-ups are recorded in the login_events table from the day this feature was deployed. Orders come from the orders table. No emails are shown on the dashboard.
Tech stack

React 18 + Vite (frontend, Vercel), FastAPI + SQLAlchemy (backend, Render), PostgreSQL on Neon (SQLite locally), MCP Python SDK 1.x (Streamable HTTP), Gemini through its OpenAI-compatible API (Groq is a supported alternative). See ARCHITECTURE.md.

Test logins (live site)

Fill these in before you submit. Create both accounts on the live site first.

Customer: <email> / <password>
Admin: <ADMIN_EMAIL value> / <password>
Setup (local)
cp .env.example .env          # reference only; export the values in your shell
cd backend && pip install -r requirements.txt
export JWT_SECRET=$(openssl rand -hex 32)
export GEMINI_API_KEY=...     # for Genie chat
export ADMIN_EMAIL=you@example.com   # optional, enables the admin dashboard for that account
uvicorn app.main:app --port 8000      # the dataset loads itself on first start
# second terminal
cd frontend && npm install && npm run dev

On Windows PowerShell use $env:NAME = "value" instead of export. To load the dataset by hand: python -m scripts.import_dataset. On Codespaces, make port 8000 public, set VITE_API_URL to its URL and FRONTEND_ORIGIN to the port 5173 URL.

Environment variables
Name	Where	Purpose
JWT_SECRET	backend, required	Signs login tokens (32+ characters)
DATABASE_URL	backend	PostgreSQL URL in production, default sqlite:///./twiggy.db
GEMINI_API_KEY, GEMINI_MODEL	backend	Genie's model (default gemini-flash-lite-latest)
GROQ_API_KEY, GROQ_MODEL	backend, optional	Use Groq instead; LLM_PROVIDER=gemini or groq forces one
LLM_TIMEOUT	backend	Seconds to wait for the model (default 30)
ADMIN_EMAIL	backend	Email of the admin account (lowercase). Unset means nobody is admin
FRONTEND_ORIGIN	backend	Exact frontend URL(s) for CORS, comma separated
SIM_STEP_SECONDS	backend	Seconds per order status step (default 60)
MCP_URL	backend, optional	Only if the API cannot reach itself on 127.0.0.1:$PORT
PRICE_IN_PER_M, PRICE_OUT_PER_M	backend, optional	Model prices for the evaluation cost line
VITE_API_URL	frontend	Backend URL, no trailing slash
Tests and evaluation
cd backend && python -m pytest -q          # 50 tests, the AI model is mocked
TEST_DATABASE_URL=postgresql://... python -m pytest -q   # use an EMPTY database: tests drop all tables
python -m scripts.evaluate 40              # server running, GEMINI_API_KEY set; writes EVALUATION.md
Deploy
Neon: create a database and copy its connection string.
Render: New > Blueprint > this repo (render.yaml). Set DATABASE_URL, GEMINI_API_KEY, FRONTEND_ORIGIN. Add ADMIN_EMAIL under Environment.
Vercel: import the repo, root directory frontend, set VITE_API_URL to the Render URL.
Put the Vercel URL in Render's FRONTEND_ORIGIN and redeploy.
Sign up a customer account and the admin account on the live site and list them under Test logins.
Until 31 January 2027, ping /health with an uptime monitor (free hosts sleep) and check free-tier limits.

The backend loads the official dataset itself when the restaurants table is empty, so a new database needs no manual import.

Colour theme

The site ships in orange. Open it with ?theme=purple (for example https://your-site.vercel.app/?theme=purple) to preview the purple theme. Both themes live in frontend/src/style.css; the default is set in frontend/src/main.jsx.

Dish pictures

Every dish shows a picture. The dataset has no photos, so each dish gets an illustrated plate chosen from its name (46 dishes, all mapped in frontend/src/dishArt.js). To use real photos, put kadai-paneer.jpg style files in frontend/public/dishes/ (name = dish name in lowercase with dashes, without Large/Combo) and list the names without .jpg in frontend/public/dishes/index.json, for example ["kadai-paneer"]. Listed photos replace the plate; a missing photo falls back to the plate.

MCP server

URL: http://localhost:8000/mcp (deployed: https://YOUR-BACKEND/mcp), Streamable HTTP, header Authorization: Bearer TOKEN. Tokens come from signing in; for tests, POST /api/eval/token returns one.

curl -s localhost:8000/api/eval/token -H 'content-type: application/json' -d '{"diet":"veg","allergens":[],"city":"Bengaluru","budget":500}'

MCP Inspector, from a terminal:

npx -y @modelcontextprotocol/inspector@0.16.8 --cli http://localhost:8000/mcp --transport http --header "Authorization: Bearer TOKEN" --method tools/list

Call a tool with --method tools/call --tool-name get_menu --tool-arg restaurant_id=R001. Tools, in the order to try them: search_restaurants, get_menu, add_to_cart (dish_id=D0001), view_cart, preview_order, place_order (confirmation_id), track_order (order_id), cancel_order (order_id).

Cursor mcp.json (not yet verified):

{"mcpServers": {"twiggy": {"url": "https://YOUR-BACKEND/mcp", "headers": {"Authorization": "Bearer TOKEN"}}}}

Verified: all eight tools with MCP Inspector CLI 0.16.8 against a local server. Not yet verified: deployed URL, Cursor, Claude Desktop.

Orders

PLACED > ACCEPTED > PREPARING > OUT_FOR_DELIVERY > DELIVERED, one step per SIM_STEP_SECONDS (default 60). Cancellation: only your own order, only while PLACED or ACCEPTED.

Budget policy

The profile budget blocks previews by default. After the user approves a higher spend, preview_order with max_total allows it. A budget the user stated, passed as max_total, is a hard limit for that preview. Above Rs 2000 a second confirmation is still required.

Genie chat (POST /api/chat/stream streams it)

POST /api/chat {"message": "..."} with a bearer token returns reply, tool_calls, preview, order, awaiting_confirmation (and error). DELETE /api/chat starts a new chat. Genie reaches data only through /mcp. place_order is hidden from the LLM: code calls it only when the next message after a preview is "yes" or "confirm". Order previews and results are written by code. Tanglish and Hinglish filler words (irukka, venum, kaattu, batao) are removed from search terms in code. Genie searches the city saved in the user's profile.

API overview

Auth: POST /api/auth/register, /login, /logout. Account: GET /api/me, GET/PUT /api/profile. Food: GET /api/restaurants, /api/restaurants/{id}/menu. Cart and orders: GET /api/cart, POST /api/cart/items, POST /api/orders/preview, POST /api/orders, GET /api/orders, GET /api/orders/{id}, POST /api/orders/{id}/cancel. Chat: POST /api/chat, POST /api/chat/stream, GET/DELETE /api/chat. Admin only: GET /api/admin/stats. Also GET /api/admin/me, GET /health, POST /api/eval/token.

Status

Verified locally: 50 tests (LLM mocked); frontend build; a browser run against the real backend covering sign-up, profile, restaurants, menu, cart, order, user dashboard, admin login redirect, admin-only access, logout and both colour themes. Not verified: live Gemini evaluation (no results yet, see EVALUATION.md), Cursor, Claude Desktop.

AI usage log

Claude generated the code, tests and documents. Record your own checks and fixes here.