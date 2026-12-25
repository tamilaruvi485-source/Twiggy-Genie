# Changelog
## Final update
- Header logo is a plate emoji; the Genie icon stays in the chat box only.
- Two colour themes (orange default, `?theme=purple` preview) driven by CSS variables.
- Roles: `GET /api/me` (name, email, role, profile); admin by `ADMIN_EMAIL`; admins land on the admin dashboard, customers on a new user dashboard.
- Admin dashboard: `GET /api/admin/stats`, `login_events` table, KPIs and SVG charts.
- Dish pictures on restaurant results, menus, cart, orders and the dashboard (`dishArt.js`, optional photos in `public/dishes`).
- Profile header with avatar, name, email and role; avatar chip in the navigation.
- Dataset loads itself on first start; Gemini retry in `llm.py`; Tanglish/Hinglish search-term cleaning in `agent.py`.
- Cold start: the app retries `/api/me` and list loads while the free server wakes up; avatar chip shows only once the name has loaded; clearer message when the server is asleep.
- tests/test_admin.py (7 tests). Total 50 tests. README, ARCHITECTURE, EVALUATION and .env.example updated.
## Batch 5
- React frontend; profile, order history, chat history and SSE endpoints; CORS; JWT secret length check.
- scripts/evaluate.py, ARCHITECTURE.md, render.yaml, tests/test_web.py (4 tests).
- llm.py returns token usage; tests can target PostgreSQL through TEST_DATABASE_URL.
## Batch 4
- Added app/agent.py (Genie over MCP) and app/llm.py (Groq).
- Added ChatState table, POST and DELETE /api/chat.
- Added tests/test_agent.py (10 tests) and tests/conftest.py; the server fixture moved from test_mcp.py so both files share one server.
## Batch 3
- Added app/mcp_server.py: eight typed tools at /mcp with per-user bearer auth.
- services.py: tracking, cancellation, status simulator.
- main.py: /mcp mount, auth middleware, simulator task, GET /api/orders/{id}, POST /api/orders/{id}/cancel.
- Added tests/test_mcp.py (7 tests). Existing tests unchanged.
- requirements.txt: added mcp 1.x (2.x has a different API).
- Budget enforcement unchanged; regression test added for the second-confirmation path.
- No database schema changes.