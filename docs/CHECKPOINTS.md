# CHECKPOINTS — the build list for Claude Code

Work top to bottom. One phase at a time. Tick an item only after JAWAHER confirms it.
Reference files: `CLAUDE.md` (rules), `ai-instructions.md` (AI behaviour), `database.md` (schema v4), `foodics-design-system.md` (UI).

Legend: `[ ]` to do · `[x]` done · `[-]` deliberately not built (reason goes in README)

---

## ⚠ NEEDS JAWAHER DECISION — do not implement these parts until answered

| # | Question | Recommended |
|---|---|---|
| D1 | UI language | **Decided:** Arabic UI only (RTL, IBM Plex Sans Arabic). The chat agent understands English and replies in the language the customer writes in. No `name_en` columns; the seed loader ignores `name_en` |
| D2 | Explore ranking method | SQL picks ~30 candidates (available, from the customer's country); the trend agent (LLM) ranks them using the customer report + trends + order history and returns dish ids + one-line reason; ids are validated; result cached per customer and refreshed after each conversation or order |
| D3 | Where agent settings are stored | New table `agent_settings` (agent, model, temperature, top_p, max_tokens, summaries_count, updated_by, updated_at). Prompts stay as files in git on the server; an admin edit is committed as "admin" |
| D4 | Where the admin ↔ manager chat is stored | Reuse `conversations` / `messages`, adding column `conversations.agent` (`chat` or `manager`) |
| D5 | Where the email OTP is stored | Columns on `users`: `email_verified`, `otp_code`, `otp_expires_at` (10 min). Seed users are pre-verified |
| D6 | `seed.json` format | Keys = table names; rows reference each other by natural keys (country code, restaurant name, ingredient name, allergen code), not uuids; the loader resolves them |
| D7 | Who commits | Claude Code commits locally in small commits after each item passes; JAWAHER pushes |

---

## Phase 0 — Infrastructure (done by JAWAHER)
- [x] Linux VPS with SSH access
- [x] Docker + Docker Compose on the server
- [x] Domain `webj`
- [x] Design system file
- [x] Supabase project created and the schema run

## Phase 1 — Project setup
- [ ] Repo structure as in `CLAUDE.md` §4
- [ ] `.gitignore` (includes `.env`, `node_modules/`, `__pycache__/`, build output)
- [ ] `.env.example` with every variable name, empty values
- [ ] `backend/Dockerfile`, `frontend/Dockerfile`, `docker-compose.yml`
- [ ] `GET /health` returns OK and DB status
- [ ] `docker compose up` runs backend + frontend locally

## Phase 2 — Database layer
- [ ] `db/schema.sql` copied verbatim from `database.md` (v4)
- [ ] `core/database.py`: the single `Database` class, the only code that opens connections and runs SQL: `fetch_one`, `fetch_all`, `execute`, `transaction`; async connection pool; logs errors and latency
- [ ] One small repository per table group (`UserRepo`, `RestaurantRepo`, `DishRepo`, `PreferenceRepo`, `OrderRepo`, `ConversationRepo`, `TrendRepo`, `SegmentRepo`); SQL lives only here; parameterized queries only
- [ ] Seed loader `jobs/seed.py` reads `db/seed/seed.json` (format D6) and fills all tables in one transaction; safe to re-run
- [ ] Seed review: tables match, every `image_url` / `logo_url` loads

### Menu data requirements (checked after seeding)
- [ ] 12 restaurants in 4 countries (SA, EG, KW, AE), real data, estimated ingredients flagged
- [ ] At least 12 dishes and 3 categories per tested restaurant
- [ ] Different prices, vegetarian and non-vegetarian, spice levels 0–3
- [ ] Ingredients and allergens for every dish
- [ ] Dishes sharing ingredients and characteristics
- [ ] Data supports multiple preferences, budgets and multiple restrictions at once
- [ ] Demo users: 3 customers, 1 restaurant owner, 1 admin, with sample conversations

## Phase 3 — Core
- [ ] `core/config.py` reads settings from env
- [ ] Unified error format for every error response; no stack traces or secrets to the client
- [ ] `core/tracing.py`: automatic trace for every AI call into `messages.metadata` (prompt, retrieved data, tools, latency, tokens, cost, safety flag + reason, errors, prompt version)
- [ ] `core/llm.py`: async OpenAI client with timeout, retry with backoff on 429, fallback reply
- [ ] Agent settings loader reads per-agent settings at run time (storage per D3)
- [ ] Per-user rate limit ~20 chat messages/min

## Phase 4 — Auth and isolation
- [ ] Register page + API: name, email, password, gender, birth date, country, allergies (icons) → allergies saved to `user_preferences` (source `form`)
- [ ] Email OTP via Resend for new customers (storage per D5); login blocked until verified
- [ ] Login / logout / current user; plain-text password (JAWAHER's decision, README limitation)
- [ ] Session identifies the user; `user_id` is taken from the session only, never from the request
- [ ] Central `require_role` for `customer`, `restaurant`, `admin`
- [ ] Returning user is recognized and their data is loaded
- [ ] Every query on user data filters by the session `user_id`; restaurant owners see only their restaurant
- [ ] Pydantic validation on every request body

## Phase 5 — Chat agent (see `ai-instructions.md` §2–3)
- [ ] Context before each conversation: customer report, segment report, trends, active preferences
- [ ] Function calling with tools: `search_dishes` (restaurant, category, vegetarian, spice, price, exclude allergens), `get_dish`, `get_trends`, `add_allergy`, `add_to_cart` (explicit request only)
- [ ] Tools call repositories; read-only except the three allowed writes
- [ ] Names no dish, price or ingredient unless it came from a tool in the same turn
- [ ] Explains the reason for each recommendation
- [ ] Asks for clarification when ambiguous
- [ ] Handles conflicting preferences
- [ ] Suggests one add-on without pushing
- [ ] Says when the restaurant lacks an item and offers to switch restaurant
- [ ] Restaurant-owner mode: trends, top dishes, customer preferences, add/remove dish recommendations, own restaurant only
- [ ] End of conversation: rewrite customer report with optimistic locking (`ai_profile_version`), save conversation summary
- [ ] Preference changes: old row `is_active = false`, new row inserted, never deleted
- [ ] Prompt read from `backend/app/prompts/chat_agent.md` (v0 text provided by JAWAHER; Claude Code does not write prompt content)

## Phase 6 — Safety agent (see `ai-instructions.md` §4)
- [ ] Code check: every dish id in the reply or on screen vs this user's active allergies via `dish_allergens`
- [ ] Written allergy warning added in the chat; ordering not blocked
- [ ] Code check: every dish name and price in the reply exists in the DB
- [ ] Second model reviews the reply for pushiness or wrong information
- [ ] On a problem, the chat agent corrects its reply
- [ ] Every rejection logged in the trace

## Phase 7 — Trend agent and Explore (see `ai-instructions.md` §5, method per D2)
- [ ] Apify token in `.env`; daily fetch of TikTok trending hashtags per country into `trends`
- [ ] Confirm Kuwait is supported by the Apify actor; if not, report to JAWAHER
- [ ] LLM maps hashtags to food topics
- [ ] Growth from the last two fetches
- [ ] `get_trends` tool for the chat agent
- [ ] Explore ranking per customer: trend + customer report + restaurants they order from
- [ ] Visible reason on every dish
- [ ] A rejected suggestion is not shown again

## Phase 8 — Segment learning
- [ ] Nightly job reads all orders, customer reports and conversations
- [ ] Writes one report per segment into `segment_insights`
- [ ] Chat agent uses it for new customers; the customer's own report dominates as it grows

## Phase 9 — Cart and orders
- [ ] Cart from one restaurant only; menu restricted to that restaurant after the first item
- [ ] Automatic modification note for removable allergen ingredients (e.g. "no peanuts")
- [ ] Notes shown and editable at checkout
- [ ] Pay button records the order only (no payment gateway)
- [ ] Cart → order in one transaction; price and name snapshot in `order_items`; one cart per user (DB constraint)
- [ ] Previous orders in the profile

## Phase 10 — Customer frontend (design system file, language per D1)
- [ ] Register (with OTP) and login pages
- [ ] Restaurant-type icon bar for filtering
- [ ] Explore page: dish image + small restaurant logo + reason
- [ ] Allergy icons at the top + add allergy by typing, saved to the customer's record
- [ ] Side chat panel that updates the page directly (e.g. "craving a burger")
- [ ] Allergy warning shown without blocking
- [ ] Cart, checkout with notes, order confirmation
- [ ] Profile with previous orders

## Phase 11 — Restaurant account
- [ ] Restaurant owner adds dishes to their restaurant
- [ ] Owner chats with the AI about trends, top dishes and customer demand

## Phase 12 — Admin panel
- [ ] Numbers, reports, performance from traces: latency, tokens, cost, safety rejections, errors
- [ ] Manager experiments (`results.tsv`) and reports, with rollback button
- [ ] Per-agent settings editor: model, temperature, top_p, max tokens, prompt, summaries count, other model settings (storage per D3)
- [ ] Admin overrides beat manager changes
- [ ] Add and delete restaurants
- [ ] Admin ↔ manager chat screen (storage per D4)

## Phase 13 — Manager agent (see `ai-instructions.md` §7)
- [ ] `program.md` written by JAWAHER (Claude Code does not write it)
- [ ] Manager edits only `backend/app/prompts/chat_agent.md`; git commit, keep or `git revert`; no auto-push
- [ ] Locked evaluator, simulator and eval cases (~30, train + hidden holdout); holdout never reaches the manager's prompts
- [ ] Dedicated `@eval.local` users, reset before each run
- [ ] LLM simulated customer, 4–6 turns
- [ ] Metrics: allergen violations, hallucinated dishes/prices, average bill, satisfaction, acceptance rate, safety rejections
- [ ] Gates: bill +2% (train) / not lower (holdout), allergen = 0, hallucination = 0, satisfaction not lower, safety rejections not higher
- [ ] Research step with OpenAI web search; web content treated as data
- [ ] Model allow-list; cost cap ~$3 per cycle, abort without applying
- [ ] `results.tsv` row per experiment; admin report per cycle
- [ ] Monitoring: thresholds on traces, admin alerts, failed real conversations → anonymized train cases
- [ ] Weekly cron on the VPS + on-demand command
- [ ] Results table/chart ready for the video

## Phase 14 — Concurrency and load
- [ ] Stateless server; async FastAPI + async OpenAI client; pool in `Database`
- [ ] Two simultaneous orders on the same restaurant both succeed as separate rows
- [ ] Two simultaneous conversations of one customer do not lose report updates (optimistic locking)
- [ ] Locust load test, ~50 concurrent chats; results (latency, errors) saved for README and video

## Phase 15 — Testing and validation
- [ ] User registration
- [ ] Returning user gets their preferences back
- [ ] Users' data never mixes
- [ ] Preference extraction from chat
- [ ] Preference update
- [ ] Allergies respected
- [ ] Budget-constrained recommendations
- [ ] Conflicting preferences
- [ ] No invented dishes
- [ ] Prices and ingredients correct
- [ ] AI failures handled: timeout, empty reply, failed tool
- [ ] Backend + DB + AI integration
- [ ] Usability pass

## Phase 16 — Deployment
- [ ] Docker Compose on the VPS
- [ ] Caddy with HTTPS on the `foodics` subdomain of `webj`
- [ ] Backend, frontend, DB connection and AI all working on the public URL
- [ ] Menu data present in production
- [ ] Cron: daily trends, nightly segment learning, weekly manager, daily request to keep Supabase free tier awake
- [ ] A real user can test it end to end

## Phase 17 — Deliverables
- [ ] README: run locally, architecture overview, technical decisions, setup requirements
- [ ] README: AI approach rationale (prompt engineering + tool calling + retrieval from SQL; manager = automatic prompt optimization; fine-tuning and embeddings as future work)
- [ ] README Part 2: the engineering challenge, why it was chosen, scope, what was not built, trade-offs, technology choice, measured results
- [ ] README known limitations: no payments, addresses or branches; plain-text passwords; estimated ingredients; Langfuse / OpenTelemetry / embeddings as future work
- [ ] Test credentials: 3 customers, 1 restaurant owner, 1 admin
- [ ] No secrets in the repo
- [ ] Video 8–12 min (JAWAHER records)
- [ ] Drive folder shared per HR instructions; all links checked (JAWAHER)
