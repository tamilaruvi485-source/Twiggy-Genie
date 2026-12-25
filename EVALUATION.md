# Evaluation report

## Status
**The live evaluation has not been run yet, so there are no pass or fail results in this file.**
Running the script below replaces this file with the real report.

## What the evaluation does
- Sends each of the 40 sample intents from `data/intents.json` to Genie through `POST /api/chat`
- Checks the cart against the official dishes: diet, allergens, budget, closed restaurants and the intent's own `expect` rule
- Records pass or fail, the tools used, token use and cost for every intent

## How to run it
1. Start the backend with `GEMINI_API_KEY` set
2. In `backend`: `python -m scripts.evaluate 40`
3. The script writes the result table to this file

## Dataset facts found before the run
These come from checking the intents against the dataset with search only. Genie itself was not involved.
- **Intent 34** has no possible match: Hyderabad has no open vegetarian dish without tree nuts at ₹150 or less. Genie should say so instead of adding something unsafe.
- **Intent 5** asks for Paneer Biryani in Pune, but no open Pune restaurant has it. Genie should offer an alternative.

## What is covered by automated tests today
50 backend tests (AI model mocked) cover diet and allergen blocking, budget limits, closed restaurants, confirmation rules (expired, reused, stale and other users' ids), the second confirmation above ₹2,000, all eight MCP tools, order tracking and cancellation, roles and admin access.