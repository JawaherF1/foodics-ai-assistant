# Foodics AI Ordering Assistant

An Arabic-first food ordering app where customers order through a chat assistant that remembers them, respects their allergies, and only names dishes and prices that really exist. Restaurant owners get their own assistant, and admins get a control panel. A manager agent improves the chat prompt on its own, behind safety gates.

## Quick start (local)

Requirements: Docker Desktop, a Supabase project with `db/schema.sql` applied, and API keys for OpenAI, Apify and Resend.

1. Create the secret files in `secrets/`, one value per file, no newline. The folder is git-ignored.

   | File | Used by | Value |
   |---|---|---|
   | `database_url.txt` | backend | Supabase **session pooler** URL (port 5432) |
   | `session_secret.txt` | backend | any long random string |
   | `openai_api_key.txt` | gateway | OpenAI key |
   | `apify_token.txt` | gateway | Apify token |
   | `resend_api_key.txt` | gateway | Resend key (sending access) |
   | `supabase_service_role_key.txt` | gateway | Supabase service-role key (image copy only; may be empty) |

2. Copy `.env.example` to `.env` and set `SUPABASE_URL` (your project's `https://<ref>.supabase.co`).

3. Start the stack:

   ```bash
   docker compose up -d --build
   ```

4. Load the menu data. The seed file is not part of this repository; `app/jobs/seed.py` documents the format (decision D6 in `docs/CHECKPOINTS.md`):

   ```bash
   docker compose run --rm -v /path/to/seed:/data:ro backend python -m app.jobs.seed /data/seed.json
   ```

5. Open http://localhost:8080.

Optional one-off jobs:

```bash
docker compose run --rm backend python -m app.jobs.upload_images   # copy images to Supabase Storage
docker compose run --rm backend python -m app.jobs.trends          # fetch TikTok trends now
docker compose run --rm backend python -m app.jobs.segments        # rebuild segment reports now
docker compose run --rm backend python -m app.jobs.manager_cycle   # one manager cycle now
```

The `scheduler` service runs these jobs on its own (all times UTC): segments daily at 01:00, trends daily at 03:00, Supabase keep-alive daily at 06:00, and the manager every Sunday at 02:00.

## Deployment

Live at **https://foodics.webj.online**. Production uses the same containers plus `docker-compose.prod.yml`:
- The frontend publishes no port and joins a shared `web` network.
- A shared Caddy reverse proxy terminates HTTPS and forwards to `foodics-frontend:80`.
- Session cookies are `Secure`.

```bash
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build
```

Secrets are copied to the server separately; they are never in the repository. Run the `scheduler` in one environment only, otherwise the jobs run twice against the shared database.

## Test accounts

Test credentials (customer, restaurant owner and admin) are shared privately with the reviewers; no password is stored in this repository.

## Architecture

```
browser ──► frontend (Caddy + React) ──/api──► backend (FastAPI) ──► Supabase PostgreSQL (internet, TLS)
                                                   │ gateway_internal: backend + gateway only, no internet route
                                                   ▼
                                              gateway ──► OpenAI · Apify · Resend · Supabase Storage
scheduler (same image as backend) ── cron-like jobs
```

- **gateway** is the only container that holds third-party API keys, as Docker secrets. It forwards an allow-list of routes and adds the key itself. The frontend cannot reach the gateway. The backend and scheduler do have outbound internet access, because they must reach the hosted Supabase database. So the guarantee is that **a compromised backend holds no API keys to steal or misuse**; it is not network isolation. Restricting backend egress to the Supabase host would need a host firewall rule, which is out of scope for the demo.
- **backend** layers: `api → services → repositories → Database`. `core/database.py` is the only code that opens connections or runs SQL. All SQL lives in `repositories/` and is parameterized.
- **Isolation.** `user_id`, role, country and restaurant always come from the signed session, never from the request. Every customer query is filtered by the customer's country. The cart holds one restaurant only: once it has items, other restaurants are hidden, and the API rejects dishes from them.

### Agents

| Agent | Talks to | What it does |
|---|---|---|
| Chat | customers, restaurant owners | Function calling over tools (`search_dishes`, `get_dish`, `get_trends`, `add_allergy`, `save_preference`, `add_to_cart`; owners also get `get_top_dishes` and `get_customer_preferences`). The prompt is `backend/app/prompts/chat_agent.md`. |
| Safety | nobody | Runs on every reply. Code checks every shown dish against the customer's active allergies (it adds a warning and never blocks). Code checks that dish names and prices came from a tool in the same turn. A second model reviews for pushiness or wrong information. On a problem, the chat agent rewrites once. Every rejection is traced. |
| Trend | nobody | Fetches daily TikTok hashtags through Apify and maps them to food topics. Ranks the Explore screen per customer: about 30 SQL candidates go to the LLM, ids are validated, each pick gets a reason, and a rule-based order is the fallback. |
| Segment learning | nobody | Nightly, writes one report per country, gender and age band. New customers lean on it until their own report grows. |
| Manager | admin | autoresearch loop over `chat_agent.md` (see below). |

**Memory.** Each customer has a plain-text report (`users.ai_profile`). It is rewritten when a conversation ends (after checkout, on "New chat", or after 30 minutes of inactivity) using optimistic locking: if another conversation saved first, the agent re-reads, merges, and retries once. Preferences are never deleted; a change deactivates the old row and inserts a new one.

**Tracing.** Every AI call is recorded automatically in `messages.metadata`: prompt, tools and results, latency, tokens, cost, safety flags, errors and prompt version. The admin panel reads its numbers from these traces.

## AI approach

- **Prompt engineering, tool calling, and retrieval from SQL.** The model never sees menu facts in its prompt; it gets them from tools in the same turn, which the safety agent enforces. This keeps answers grounded in a menu that changes, without embeddings or a vector store.
- **Automatic prompt optimization (manager agent).** One cycle does the following:
  1. Monitor traces against thresholds.
  2. Research with OpenAI web search, treating web content as data.
  3. Change `chat_agent.md` once.
  4. Evaluate the current and changed prompt with an LLM-simulated customer (4–6 turns) talking to the real chat agent on 20 train cases plus 10 hidden holdout cases. The holdout is never shown to the manager.
  5. Keep the change only if every gate holds: average bill +2% on train and not lower on holdout, allergen violations = 0, invented dishes or prices = 0, satisfaction not lower, safety rejections not higher.

  Prompt edits are commits in a separate git history (`prompt_history` volume). A failed experiment is committed and then reverted, so the log stays complete. The cost cap is $3 per cycle, and the cycle aborts without applying anything when it is reached. An admin edit always wins over the manager. Real conversations that failed become anonymized train cases.
- **Future work:** fine-tuning, embeddings for fuzzy dish search, and Langfuse or OpenTelemetry.

## Technical decisions

| Decision | Why |
|---|---|
| FastAPI async, psycopg 3 pool, plain SQL | Small surface and explicit queries. Stateless API instances. |
| Signed HttpOnly session cookie (HMAC) | Stateless; JavaScript cannot read it; the user is loaded from the database on each request. |
| Egress gateway container | A compromised backend cannot leak API keys. |
| Agent settings in `agent_settings` | Model, temperature, top_p, max tokens and summaries are editable at run time without a redeploy. |
| Caddy inside the frontend image | Serves the SPA and proxies `/api`, so the app has a single origin locally and in production. |
| Arabic RTL UI on the Foodics design system | IBM Plex Sans Arabic, `#440099`, Console-style controls. The chat replies in the customer's language. |

## Tests and measured results

```bash
docker compose run --rm --no-deps -e API_URL=http://frontend/api \
  -v ./backend/tests:/srv/tests -v ./backend/pytest.ini:/srv/pytest.ini --user root backend \
  sh -c "pip install -q pytest==8.3.4 pytest-asyncio==0.24.0 && python -m pytest -q"
```

- **33 tests pass.** Unit tests cover sessions, segments, the safety checks, the manager gates, the rate limit, and the agent loop under timeout, empty reply, failed tool and endless tool calls. Integration tests use the real database and running API: OTP registration and attempt limit, logout revocation, returning user, country isolation, user isolation, the single-restaurant cart, price and name snapshots, allergy warnings that do not block, preference history, two simultaneous orders, two simultaneous first cart adds, the cart quantity cap, and concurrent report saves (optimistic locking).
- **Load test** (`loadtest/`, Locust, 50 concurrent customers, 90 s, browse and cart). The run used dedicated load users, which were removed afterwards. Measured from a laptop in Saudi Arabia to Supabase in Frankfurt:

  | Requests | Failures | Median response | 95th percentile |
  |---|---|---|---|
  | 1,665 | 0% | 1.1 s | 1.7 s |

  Most of that time is network distance (about five database round trips per page). Set `LOAD_CHAT=1` to include chat traffic.

## Known limitations

- Passwords are stored in plain text by design decision for the demo; production would use bcrypt or argon2.
- No payments, delivery addresses or branches. "Pay" records the order only.
- Menu data comes from indexmenus.com. Some ingredients and all allergen mappings are estimates, and restaurants outside Saudi Arabia use approximate prices.
- The Apify trend actor covers Saudi Arabia, Egypt and the UAE. **Kuwait has no trend data**, and other countries' trends are never shown there.
- Each restaurant has 8–11 dishes in the seed data, below the brief's 12.
- Until the Resend domain is verified, OTP emails reach only the account owner's address.
- Per-process state: the chat rate limit (20 messages per minute), the OTP attempt and resend limits, the Explore cache and the logout denylist. Several backend replicas would need a shared store, or a `users.session_version` column for logout.
