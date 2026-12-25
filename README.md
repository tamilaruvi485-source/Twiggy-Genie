# 🍽️ Twiggy Genie

> Order food from **any AI assistant over MCP**, or from Twiggy's own web chat. Always within your **diet, allergies, budget and delivery time**, and **never without your confirmation**.

| | |
|---|---|
| 🌐 **Live app** | https://twiggy-genie-blush-three.vercel.app |
| ⚙️ **API** | https://twiggy-genie-api-wpzp.onrender.com (`/health`) |
| 🔌 **MCP server** | https://twiggy-genie-api-wpzp.onrender.com/mcp |
| 📐 **Design** | [ARCHITECTURE.md](ARCHITECTURE.md) |

---

## ✨ Features

### 🧞 Genie, the AI food agent
- Talk in **English, Tanglish or Hinglish**: *"spicy veg food under 300"*, *"biryani venum"*
- Searches, adds to cart, previews and orders in plain language
- Replies **stream live** and the **tools Genie used are shown**
- Uses the **same MCP tools** as any outside AI assistant

### 🔌 MCP server
- Remote, **Streamable HTTP**, bearer token **per user**
- **8 tools:** `search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order`
- Works from Cursor, Claude Desktop or any MCP client

### 🛡️ Safety enforced in backend code, not in prompts
- ✅ Diet and allergens checked at add, preview and place (unknown allergen data = excluded)
- ✅ Closed restaurants blocked
- ✅ Budget limit, with a **second confirmation above ₹2,000**
- ✅ Order needs an explicit **"yes"**. The AI model **cannot see** `place_order`
- ✅ Confirmation is single-use, expires in 5 minutes and is tied to the exact cart

### 🛒 Web app
- Sign up, log in, log out, profile (diet, allergens, city, budget, address)
- Restaurants with **dish pictures**, menus, cart, orders with **live status**, cancellation
- **User dashboard:** orders placed, total spent, active orders, cart size, latest order

### 📊 Admin dashboard
- 12 KPIs and 9 charts (details below)

### 📦 Official dataset
- **120 restaurants** in 6 cities and **3,000 dishes**, loaded automatically on first start

---

## 👥 Roles

| | 🙋 Customer | 🧑‍💼 Admin |
|---|---|---|
| Lands on after login | User dashboard `#dashboard` | Admin dashboard `#admin` |
| Chat, restaurants, cart, orders, profile | ✅ | ✅ |
| `/api/admin/*` | ❌ 403 | ✅ |

- The **admin** is the account whose email equals the `ADMIN_EMAIL` environment variable
- Everyone else is a customer
- There is **no way to become admin from the app**
- The role is checked **on the server**. Hiding the Admin tab in the UI is only cosmetic

---

## 📊 Admin dashboard

Refreshes every 15 seconds. Days and hours are in IST. No user emails are shown.

**KPIs:** total users · active today · logins today · sign-ups today · active in 7 days · orders today · live orders · total orders · revenue · average order value · cancel rate · repeat customers

**Charts:**
- 7-day line chart: logins, sign-ups, orders
- Orders by status (donut)
- Top 5 dishes · top restaurants
- Orders by city · by cuisine
- Users by diet
- Peak hours
- Recent orders table

> Logins and sign-ups are counted from the day this feature was deployed (`login_events` table).

---

## 🧰 Tech stack

| Layer | Technology | Hosted on |
|---|---|---|
| Frontend | React 18 + Vite | Vercel |
| Backend | FastAPI + SQLAlchemy | Render |
| Database | PostgreSQL (SQLite locally) | Neon |
| MCP | MCP Python SDK 1.x, Streamable HTTP | with the backend |
| AI model | Gemini via its OpenAI-compatible API (Groq also supported) | Google |

---

## 🔑 Test logins (live site)

| Role | Email | Password |
|---|---|---|
| 🙋 Customer | `<fill in>` | `<fill in>` |
| 🧑‍💼 Admin | `<fill in, same as ADMIN_EMAIL>` | `<fill in>` |

> Create both accounts on the live site first. Use dummy passwords only.
> The free server sleeps when idle, so the **first request can take about a minute**.

---

## 🚀 Run locally

1. **Backend**
   ```bash
   cd backend && pip install -r requirements.txt
   export JWT_SECRET=$(openssl rand -hex 32)
   export GEMINI_API_KEY=...              # for Genie chat
   export ADMIN_EMAIL=you@example.com     # optional: makes this account the admin
   uvicorn app.main:app --port 8000       # the dataset loads itself on first start
   ```
2. **Frontend** (second terminal)
   ```bash
   cd frontend && npm install && npm run dev
   ```
3. Open http://localhost:5173

Notes:
- Windows PowerShell: use `$env:NAME = "value"` instead of `export`
- Load the dataset by hand: `python -m scripts.import_dataset`
- Codespaces: make port 8000 public, set `VITE_API_URL` to its URL and `FRONTEND_ORIGIN` to the port 5173 URL

### ⚙️ Environment variables

| Name | Where | Purpose |
|---|---|---|
| `JWT_SECRET` | backend, **required** | Signs login tokens (32+ characters) |
| `DATABASE_URL` | backend | PostgreSQL URL in production. Default `sqlite:///./twiggy.db` |
| `GEMINI_API_KEY`, `GEMINI_MODEL` | backend | Genie's model (default `gemini-flash-lite-latest`) |
| `GROQ_API_KEY`, `GROQ_MODEL` | backend, optional | Use Groq instead. `LLM_PROVIDER=gemini` or `groq` forces one |
| `LLM_TIMEOUT` | backend | Seconds to wait for the model (default 30) |
| `ADMIN_EMAIL` | backend | Admin account email, lowercase. Unset means nobody is admin |
| `FRONTEND_ORIGIN` | backend | Exact frontend URL(s) for CORS, comma separated |
| `SIM_STEP_SECONDS` | backend | Seconds per order status step (default 60) |
| `MCP_URL` | backend, optional | Only if the API cannot reach itself on `127.0.0.1:$PORT` |
| `PRICE_IN_PER_M`, `PRICE_OUT_PER_M` | backend, optional | Model prices for the evaluation cost line |
| `VITE_API_URL` | frontend | Backend URL, no trailing slash |

---

## ☁️ Deploy

1. **Neon:** create a database and copy its connection string
2. **Render:** New → Blueprint → this repo (`render.yaml`). Set `DATABASE_URL`, `GEMINI_API_KEY`, `FRONTEND_ORIGIN`. Add `ADMIN_EMAIL` under Environment
3. **Vercel:** import the repo, root directory `frontend`, set `VITE_API_URL` to the Render URL
4. Put the Vercel URL in Render's `FRONTEND_ORIGIN` and redeploy
5. Sign up a customer and the admin account on the live site and list them under **Test logins**
6. Until 31 January 2027, ping `/health` with an uptime monitor (free hosts sleep)

The backend loads the official dataset itself when the restaurants table is empty, so a new database needs no manual import.

---

## 🧪 Tests and evaluation

```bash
cd backend && python -m pytest -q                       # 50 tests, the AI model is mocked
TEST_DATABASE_URL=postgresql://... python -m pytest -q  # use an EMPTY database: tests drop all tables
python -m scripts.evaluate 40                           # server running, GEMINI_API_KEY set; writes EVALUATION.md
```

---

## 🔌 Using the MCP server

- **URL:** `https://twiggy-genie-api-wpzp.onrender.com/mcp` (local: `http://localhost:8000/mcp`)
- **Header:** `Authorization: Bearer TOKEN`. Tokens come from signing in. For tests, `POST /api/eval/token` returns one

```bash
curl -s localhost:8000/api/eval/token -H 'content-type: application/json' \
  -d '{"diet":"veg","allergens":[],"city":"Bengaluru","budget":500}'
```

**MCP Inspector (terminal):**
```bash
npx -y @modelcontextprotocol/inspector@0.16.8 --cli http://localhost:8000/mcp \
  --transport http --header "Authorization: Bearer TOKEN" --method tools/list
```
Call a tool with `--method tools/call --tool-name get_menu --tool-arg restaurant_id=R001`.

**Order to try the tools:**
1. `search_restaurants` → 2. `get_menu` → 3. `add_to_cart` (`dish_id=D0001`) → 4. `view_cart` → 5. `preview_order` → 6. `place_order` (`confirmation_id`) → 7. `track_order` → 8. `cancel_order`

**Cursor `mcp.json`** (not yet verified):
```json
{"mcpServers": {"twiggy": {"url": "https://YOUR-BACKEND/mcp", "headers": {"Authorization": "Bearer TOKEN"}}}}
```

---

## 📋 Rules at a glance

### Orders
`PLACED` → `ACCEPTED` → `PREPARING` → `OUT_FOR_DELIVERY` → `DELIVERED`, one step per `SIM_STEP_SECONDS`.
Cancel: only **your own** order, only while `PLACED` or `ACCEPTED`.

### Budget policy
- The **profile budget blocks** previews by default
- After the user approves a higher spend, `preview_order` with `max_total` allows it
- A budget the user **states in the request** is a **hard limit** for that preview
- Above **₹2,000** a second confirmation is still required

### Genie chat
- `POST /api/chat` returns `reply`, `tool_calls`, `preview`, `order`, `awaiting_confirmation` (and `error`). `POST /api/chat/stream` streams it. `DELETE /api/chat` starts a new chat
- Genie reaches data **only through `/mcp`**
- Code calls `place_order` **only** when the next message after a preview is "yes" or "confirm"
- Tanglish and Hinglish filler words (*irukka, venum, kaattu, batao*) are removed from search terms in code
- Genie searches the **city saved in the user's profile**

---

## 🎨 Colour theme and 🖼️ dish pictures

- **Theme:** ships in orange. Add `?theme=purple` to the URL to preview purple. Both live in `frontend/src/style.css`. The default is set in `frontend/src/main.jsx`
- **Pictures:** the dataset has no photos, so each of the 46 dishes gets an illustrated plate chosen from its name (`frontend/src/dishArt.js`)
- **Real photos:** put `kadai-paneer.jpg` style files in `frontend/public/dishes/` and list the names (without `.jpg`) in `frontend/public/dishes/index.json`, for example `["kadai-paneer"]`. A missing photo falls back to the plate

---

## 🔗 API overview

| Area | Endpoints |
|---|---|
| Auth | `POST /api/auth/register`, `/login`, `/logout` |
| Account | `GET /api/me`, `GET` / `PUT /api/profile` |
| Food | `GET /api/restaurants`, `GET /api/restaurants/{id}/menu` |
| Cart and orders | `GET /api/cart`, `POST /api/cart/items`, `POST /api/orders/preview`, `POST /api/orders`, `GET /api/orders`, `GET /api/orders/{id}`, `POST /api/orders/{id}/cancel` |
| Chat | `POST /api/chat`, `POST /api/chat/stream`, `GET` / `DELETE /api/chat` |
| Admin only | `GET /api/admin/stats` |
| Other | `GET /api/admin/me`, `GET /health`, `POST /api/eval/token` |

---

## ✅ Status

| Item | State |
|---|---|
| 50 automated tests (AI model mocked) | ✅ Passing |
| Frontend build | ✅ |
| Browser run on the real backend: sign-up, profile, restaurants, menu, cart, order, dashboards, admin redirect, admin-only access, logout, both themes | ✅ |
| Deployed on Vercel + Render + Neon | ✅ |
| Live evaluation of the 40 intents | ⏳ Not run yet, see [EVALUATION.md](EVALUATION.md) |
| MCP from Cursor / Claude Desktop | ⏳ Not verified yet |

---

## 🤖 AI usage log

Claude generated the code, tests and documents. Record your own checks and fixes here.
