# 🏗️ Architecture

## 1. System diagram

```mermaid
flowchart LR
  U["React + Vite<br/>Vercel"] -->|"REST + SSE, JWT"| A["FastAPI<br/>Render"]
  X["External MCP client<br/>Cursor, Claude Desktop"] -->|"Streamable HTTP + bearer"| M["/mcp: 8 tools"]
  A --> G["Genie agent"]
  G -->|"user's own token"| M
  G --> L["Gemini LLM"]
  A --> S["services.py<br/>all business rules"]
  M --> S
  A --> R{"admin_user check"}
  R -->|"ADMIN_EMAIL only"| ST["/api/admin/stats"]
  S --> D[("PostgreSQL<br/>Neon")]
  ST --> D
```

**In one line:** the website and every MCP client go through the **same rules in `services.py`**, so a safety rule can never be skipped by choosing a different door.

---

## 2. Code map

| Path | Job |
|---|---|
| `frontend/src/main.jsx` | All pages and components |
| `frontend/src/dishArt.js` | Dish picture (illustrated plate) from the dish name |
| `frontend/src/style.css` | Orange and purple themes |
| `backend/app/main.py` | REST API, auth, roles, admin stats, `/mcp` mount |
| `backend/app/services.py` | **All business rules** (diet, allergens, budget, confirmation, orders) |
| `backend/app/mcp_server.py` | The 8 MCP tools |
| `backend/app/agent.py` | Genie: tool loop, guards, confirmation handling |
| `backend/app/llm.py` | Gemini / Groq client with retries |
| `backend/app/models.py` | Database tables |
| `backend/scripts/` | Dataset import, evaluation runner |

---

## 3. How a request flows

### Frontend
- Hash routes: `#dashboard` `#admin` `#chat` `#restaurants` `#menu/ID` `#cart` `#orders` `#profile`
- After login the app calls `/api/me`: **admins go to `#admin`, customers to `#dashboard`**
- Every request carries the bearer token. A 401 clears it and returns to login
- If the free server is asleep, `/api/me` and list loads **retry** every 4 seconds
- Chat uses **SSE**. The theme is a `data-theme` attribute on `<html>`

### Backend
- REST handlers call `services.py` inside a request-scoped session
- Genie and outside clients use `/mcp`, which calls the **same** services
- On startup: create tables → start the order simulator → if there are no restaurants, **load the official dataset** in the background

---

## 4. Data model

| Table | Holds | Relations |
|---|---|---|
| `users` | email, password hash, profile (diet, allergens, city, address, budget), `cart_version`, `token_version` | 1-N cart_items, confirmations, orders, login_events · 1-1 chat_states |
| `restaurants` | name, city, cuisine, open/closed, rating | 1-N dishes |
| `dishes` | name, price, veg class, allergens, spice, prep time | belongs to a restaurant |
| `cart_items` | dish, quantity | belongs to a user, points to a dish |
| `confirmations` | id, expiry, hash of cart + prices + address + diet + allergens, used flag | belongs to a user |
| `orders` | status, total, **items as a JSON snapshot** (dish id, name, price, quantity), timestamps | belongs to a user |
| `login_events` | user, `signup` or `login`, time | feeds the admin charts |
| `chat_states` | Genie's conversation | 1 per user |

Tables are created at startup. There is **no migration tool**: a new table appears by itself, but a new column on an old table would not.

---

## 5. Authentication and roles

- **Password:** Argon2 hash
- **Token:** 30-day JWT holding user id and `token_version`. Logout bumps the version, so old tokens stop working
- **No endpoint accepts a user id.** The user always comes from the token
- **Role is not stored.** A user is admin when their email equals `ADMIN_EMAIL`
- `GET /api/me` returns the role **for the UI only**
- The real check is on the server: `/api/admin/stats` depends on `admin_user` → **403** for non-admins, **401** without a token

---

## 6. Admin dashboard

- `GET /api/admin/stats` reads login events (last 7 days), orders, users, and the dishes and restaurants behind each order
- Returns: counts, revenue, status split, top dishes and restaurants, city and cuisine split, orders per hour, diet split, the 8 latest orders (**no emails**)
- Computed in Python per request, fine for this data size
- Charts are **plain SVG in React**, no chart library

---

## 7. Genie agent

1. Code reads limits stated in the message (budget, allergens)
2. The LLM chooses which MCP tool to call
3. **Code overrides** budget and allergen arguments and **cleans search terms** (Tanglish and Hinglish filler removed, unknown cuisines dropped)
4. The LLM **never sees `place_order`**. Code runs it only when the next message after a preview is an explicit "yes"
5. Previews and order results are **written by code**, not by the model
6. If essential information is missing, the agent asks one short question
7. `llm.py` retries 503, network and SSL errors three times

---

## 8. Order safety

### Confirmation
- Random id, **5 minute** expiry
- Tied to the user and a **hash of cart, prices, address, diet and allergens**. If anything changes, it is rejected
- **Single use**, enforced by a conditional update
- Above **₹2,000** a second confirmation id is issued

### Guardrails
- Diet, allergens (unknown = excluded) and closed restaurants are checked at **add, preview and place**
- The profile budget blocks a preview unless `max_total` is approved
- Restaurant descriptions are **never** sent to clients or the LLM (blocks prompt injection from dataset text)

---

## 9. MCP server

- Stateless **Streamable HTTP** at `/mcp`
- Every request needs a bearer token
- Tools: `search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order`

---

## 10. Streaming and evaluation

- **Streaming:** SSE sends tool calls live, then the reply in pieces after all checks. Raw model tokens are not streamed
- **Evaluation:** `scripts/evaluate.py` drives `/api/chat` and checks cart contents against `dishes.json` and each intent's `expect`

---

## 11. Deployment

**Vercel** (static frontend) → **Render** (one FastAPI service, free plan) → **Neon** (PostgreSQL). Secrets live only in the hosts' settings, never in the repo.

---

## 12. Trade-offs and limits

### Trade-offs
- One service is simple to deploy, but it scales as one
- Per-user chat locks assume one server process
- A status simulator replaces real delivery events
- Admin role comes from an environment variable: **no schema change and no admin screen to build**, but also no way to manage admins in the app
- Admin stats are computed per request instead of pre-aggregated
- Dish pictures are illustrated plates because the dataset has no photos

### Known limits
- No rate limiting
- External MCP clients can approve on a user's behalf (the server cannot prove a human agreed)
- Keyword-based chat limits can miss unusual phrasings
- City must match the dataset
- Display name is derived from the email (there is no name column)
- Login history starts when `login_events` was deployed
- The free Render plan sleeps when idle, so the first request can take about a minute