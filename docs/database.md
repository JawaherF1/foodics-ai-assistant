# Database: Final Schema (v5)

This file is the single source of truth for creating the database. It replaces `er-diagram.md` (v1/v2) and schemas v3 and v4.

**Changes in v5 (decisions D3, D4, D5):** new table `agent_settings` (per-agent model settings, D3); `conversations.agent` separates customer chats from admin ↔ manager chats (D4); `users.email_verified`, `otp_code`, `otp_expires_at` for email OTP (D5).

**Changes in v4:** `users.ai_profile` is now plain `text` (the customer report) with `ai_profile_version` for optimistic locking; new table `segment_insights`.

- Engine: PostgreSQL 15+ (Supabase). The SQL below runs as-is in the Supabase SQL Editor or with `psql`.
- 18 tables plus 1 view (`dish_allergens`), kept minimal on purpose.
- Primary keys are `uuid` (`gen_random_uuid()`, built into PostgreSQL 13+).
- Every foreign key has an index.

> **Security note (known limitation):** `users.password` is stored as plain text to keep the demo simple. In production it must be hashed with bcrypt or argon2, or handled by a managed auth service such as Supabase Auth.

---

## 1. ER diagram

```mermaid
erDiagram
    countries ||--o{ restaurants : "located in"
    countries ||--o{ users : "lives in"
    countries ||--o{ trends : "trending in"
    countries ||--o{ segment_insights : "segment of"
    cuisines ||--o{ restaurants : "categorizes"
    restaurants |o--o{ users : "staff of"
    restaurants ||--o{ categories : "has"
    restaurants ||--o{ dishes : "sells"
    categories ||--o{ dishes : "groups"
    dishes ||--o{ dish_ingredients : "made of"
    ingredients ||--o{ dish_ingredients : "used in"
    ingredients ||--o{ ingredient_allergens : "contains"
    allergens ||--o{ ingredient_allergens : "found in"
    users ||--o{ user_preferences : "has"
    allergens |o--o{ user_preferences : "about"
    ingredients |o--o{ user_preferences : "about"
    users ||--o{ orders : "places"
    restaurants ||--o{ orders : "receives"
    orders ||--o{ order_items : "contains"
    dishes ||--o{ order_items : "ordered as"
    users ||--o{ conversations : "chats"
    restaurants |o--o{ conversations : "about"
    conversations ||--o{ messages : "contains"

    countries { uuid id PK
        text code UK "SA EG KW AE"
        text name
        text currency }
    cuisines { uuid id PK
        text name UK
        text icon }
    restaurants { uuid id PK
        text name
        uuid cuisine_id FK
        uuid country_id FK
        text logo_url
        timestamptz created_at }
    users { uuid id PK
        text email UK
        text password "plain text - demo only"
        text full_name
        text role "customer restaurant admin"
        uuid restaurant_id FK "required when role = restaurant"
        text gender
        date birth_date
        uuid country_id FK
        text ai_profile "customer report"
        int ai_profile_version
        bool email_verified
        text otp_code
        timestamptz otp_expires_at
        timestamptz created_at }
    categories { uuid id PK
        uuid restaurant_id FK
        text name
        int sort_order }
    dishes { uuid id PK
        uuid restaurant_id FK
        uuid category_id FK
        text name
        text description
        numeric price
        text image_url
        bool is_vegetarian
        smallint spice_level "0 to 3"
        bool allows_modification
        bool is_available
        timestamptz created_at }
    ingredients { uuid id PK
        text name UK }
    dish_ingredients { uuid dish_id PK, FK
        uuid ingredient_id PK, FK
        bool is_removable }
    allergens { uuid id PK
        text code UK
        text name
        text icon }
    ingredient_allergens { uuid ingredient_id PK, FK
        uuid allergen_id PK, FK }
    user_preferences { uuid id PK
        uuid user_id FK
        text type "allergy like dislike diet budget"
        text value
        uuid allergen_id FK
        uuid ingredient_id FK
        text source "chat form"
        bool is_active
        timestamptz created_at }
    orders { uuid id PK
        uuid user_id FK
        uuid restaurant_id FK
        text status "cart placed preparing completed cancelled"
        numeric subtotal
        numeric total
        text currency
        text notes
        timestamptz placed_at
        timestamptz created_at }
    order_items { uuid id PK
        uuid order_id FK
        uuid dish_id FK
        text dish_name "snapshot"
        numeric unit_price "snapshot"
        int quantity
        text modification_note }
    conversations { uuid id PK
        uuid user_id FK
        uuid restaurant_id FK
        text agent "chat manager"
        text summary
        jsonb extracted_preferences
        timestamptz created_at }
    messages { uuid id PK
        uuid conversation_id FK
        text role "user assistant"
        text content
        jsonb metadata
        timestamptz created_at }
    trends { uuid id PK
        uuid country_id FK
        text hashtag
        text food_topic
        bigint views
        int rank
        timestamptz fetched_at }
    segment_insights { uuid id PK
        text segment_key UK "country|gender|age_band"
        uuid country_id FK
        text gender
        text age_band
        text report
        timestamptz updated_at }
    agent_settings { text agent PK "chat safety trend manager segment"
        text model
        numeric temperature
        numeric top_p
        int max_tokens
        int summaries_count
        text updated_by "admin manager"
        timestamptz updated_at }
```

---

## 2. Tables in short

| Table | Purpose |
|---|---|
| `countries` | The 4 supported countries (SA, EG, KW, AE) and their currency. |
| `cuisines` | Restaurant type: Gulf, Italian, Fast food… |
| `restaurants` | A restaurant, its cuisine and country. |
| `users` | Customers, restaurant staff and admins. `restaurant_id` is required when `role = 'restaurant'` and must be empty otherwise (CHECK). `ai_profile` is the plain-text customer report written by the chat agent; `ai_profile_version` increases on every save (optimistic locking). `email_verified`, `otp_code`, `otp_expires_at` hold the email OTP (valid 10 min); login is blocked until verified; seed users are pre-verified. |
| `categories` | Menu sections per restaurant (spec: 3+). |
| `dishes` | Menu items with price, image, vegetarian flag, spice 0–3 and whether modifications are allowed (spec: 12+). |
| `ingredients` / `dish_ingredients` | What each dish contains; `is_removable` means the customer can ask to remove it. |
| `allergens` / `ingredient_allergens` | Which ingredients carry which allergen. A dish's allergens are derived through its ingredients (see the `dish_allergens` view). |
| `user_preferences` | Long-term memory: one row per fact. When a preference changes, the old row is set to `is_active = false` and a new row is added, so history is kept (spec 2.4). |
| `orders` | Cart and order in one table, single restaurant per order. Only one `cart` per user (partial unique index). |
| `order_items` | Ordered dishes. Name and price are copied at order time so later menu edits don't change old orders. `modification_note` holds e.g. "no peanuts". |
| `conversations` | One chat session. `agent` is `chat` (customer or restaurant owner with the chat agent) or `manager` (admin with the manager agent). `summary` and `extracted_preferences` are written at the end so future chats start with context. |
| `messages` | Chat turns; `metadata` holds tool calls, recommended dish ids, model info. |
| `trends` | TikTok food hashtags per country. A new row is inserted per fetch, so growth = latest `views` minus the previous fetch. |
| `segment_insights` | One plain-text report per customer segment (country + gender + age band), rewritten every night from all orders, customer reports and conversations. |
| `agent_settings` | One row per agent (`chat`, `safety`, `trend`, `manager`, `segment`): model, temperature, top_p, max tokens, number of summaries loaded. Read at run time. `updated_by` records whether the admin or the manager made the last change, so a manager change never overrides an admin change. Prompts are not stored here; they stay as files in git. Empty temperature / top_p / max tokens mean "use the model default". |

---

## 3. DDL (run in order)

```sql
-- =========================================================
-- Foodics AI ordering assistant: schema v5
-- =========================================================

-- ---------- Lookups ----------
create table countries (
    id        uuid primary key default gen_random_uuid(),
    code      text not null unique check (code in ('SA','EG','KW','AE')),
    name      text not null,
    currency  text not null check (char_length(currency) = 3)
);

create table cuisines (
    id    uuid primary key default gen_random_uuid(),
    name  text not null unique,
    icon  text
);

-- ---------- Restaurants & users ----------
create table restaurants (
    id          uuid primary key default gen_random_uuid(),
    name        text not null,
    cuisine_id  uuid not null references cuisines(id),
    country_id  uuid not null references countries(id),
    logo_url    text,
    created_at  timestamptz not null default now()
);

create table users (
    id             uuid primary key default gen_random_uuid(),
    email          text not null unique,
    password       text not null,  -- plain text for the demo only; use bcrypt in production
    full_name      text not null,
    role           text not null default 'customer'
                   check (role in ('customer','restaurant','admin')),
    restaurant_id  uuid references restaurants(id),
    gender         text check (gender in ('male','female')),
    birth_date     date,
    country_id     uuid references countries(id),
    ai_profile          text not null default '',   -- customer report written by the chat agent
    ai_profile_version  int  not null default 0,    -- optimistic locking: +1 on every save
    email_verified boolean not null default false,
    otp_code       text,
    otp_expires_at timestamptz,                     -- 10 minutes after the code is sent
    created_at     timestamptz not null default now(),
    constraint users_restaurant_role_chk
        check ((role = 'restaurant') = (restaurant_id is not null))
);

-- ---------- Menu ----------
create table categories (
    id             uuid primary key default gen_random_uuid(),
    restaurant_id  uuid not null references restaurants(id) on delete cascade,
    name           text not null,
    sort_order     int  not null default 0,
    unique (restaurant_id, name)
);

create table dishes (
    id                   uuid primary key default gen_random_uuid(),
    restaurant_id        uuid not null references restaurants(id) on delete cascade,
    category_id          uuid not null references categories(id),
    name                 text not null,
    description          text,
    price                numeric(10,2) not null check (price >= 0),
    image_url            text,
    is_vegetarian        boolean  not null default false,
    spice_level          smallint not null default 0 check (spice_level between 0 and 3),
    allows_modification  boolean  not null default true,
    is_available         boolean  not null default true,
    created_at           timestamptz not null default now()
);

create table ingredients (
    id    uuid primary key default gen_random_uuid(),
    name  text not null unique
);

create table dish_ingredients (
    dish_id        uuid not null references dishes(id) on delete cascade,
    ingredient_id  uuid not null references ingredients(id),
    is_removable   boolean not null default false,
    primary key (dish_id, ingredient_id)
);

create table allergens (
    id    uuid primary key default gen_random_uuid(),
    code  text not null unique,   -- peanuts, gluten, dairy, egg, shellfish, fish, soy, tree_nuts, sesame
    name  text not null,
    icon  text
);

create table ingredient_allergens (
    ingredient_id  uuid not null references ingredients(id) on delete cascade,
    allergen_id    uuid not null references allergens(id),
    primary key (ingredient_id, allergen_id)
);

-- ---------- Memory ----------
create table user_preferences (
    id             uuid primary key default gen_random_uuid(),
    user_id        uuid not null references users(id) on delete cascade,
    type           text not null check (type in ('allergy','like','dislike','diet','budget')),
    value          text not null,
    allergen_id    uuid references allergens(id),
    ingredient_id  uuid references ingredients(id),
    source         text not null default 'chat' check (source in ('chat','form')),
    is_active      boolean not null default true,
    created_at     timestamptz not null default now()
);

-- ---------- Orders ----------
create table orders (
    id             uuid primary key default gen_random_uuid(),
    user_id        uuid not null references users(id),
    restaurant_id  uuid not null references restaurants(id),
    status         text not null default 'cart'
                   check (status in ('cart','placed','preparing','completed','cancelled')),
    subtotal       numeric(10,2) not null default 0 check (subtotal >= 0),
    total          numeric(10,2) not null default 0 check (total >= 0),
    currency       text not null check (char_length(currency) = 3),
    notes          text,
    placed_at      timestamptz,
    created_at     timestamptz not null default now()
);

create table order_items (
    id                 uuid primary key default gen_random_uuid(),
    order_id           uuid not null references orders(id) on delete cascade,
    dish_id            uuid not null references dishes(id),
    dish_name          text not null,           -- snapshot at order time
    unit_price         numeric(10,2) not null,  -- snapshot at order time
    quantity           int not null default 1 check (quantity > 0),
    modification_note  text
);

-- ---------- Conversations ----------
create table conversations (
    id                     uuid primary key default gen_random_uuid(),
    user_id                uuid not null references users(id) on delete cascade,
    restaurant_id          uuid references restaurants(id),
    agent                  text not null default 'chat' check (agent in ('chat','manager')),
    summary                text,
    extracted_preferences  jsonb not null default '{}'::jsonb,
    created_at             timestamptz not null default now()
);

create table messages (
    id               uuid primary key default gen_random_uuid(),
    conversation_id  uuid not null references conversations(id) on delete cascade,
    role             text not null check (role in ('user','assistant')),
    content          text not null,
    metadata         jsonb not null default '{}'::jsonb,
    created_at       timestamptz not null default now()
);

-- ---------- Trends ----------
create table trends (
    id          uuid primary key default gen_random_uuid(),
    country_id  uuid not null references countries(id),
    hashtag     text not null,
    food_topic  text,
    views       bigint not null default 0,
    rank        int,
    fetched_at  timestamptz not null default now()
);

-- ---------- Segment learning ----------
create table segment_insights (
    id           uuid primary key default gen_random_uuid(),
    segment_key  text not null unique,              -- e.g. 'SA|female|25-34'
    country_id   uuid not null references countries(id),
    gender       text not null check (gender in ('male','female')),
    age_band     text not null check (age_band in ('<18','18-24','25-34','35-44','45-54','55+')),
    report       text not null default '',
    updated_at   timestamptz not null default now()
);

-- ---------- Agent settings (D3) ----------
create table agent_settings (
    agent            text primary key
                     check (agent in ('chat','safety','trend','manager','segment')),
    model            text not null,
    temperature      numeric(3,2) check (temperature between 0 and 2),  -- null = model default
    top_p            numeric(3,2) check (top_p between 0 and 1),        -- null = model default
    max_tokens       int check (max_tokens > 0),                        -- null = model default
    summaries_count  int not null default 3 check (summaries_count >= 0),
    updated_by       text not null default 'admin' check (updated_by in ('admin','manager')),
    updated_at       timestamptz not null default now()
);

-- =========================================================
-- Indexes
-- =========================================================
-- Foreign keys (PostgreSQL does not index them automatically)
create index on restaurants (cuisine_id);
create index on restaurants (country_id);
create index on users (restaurant_id);
create index on users (country_id);
create index on categories (restaurant_id);
create index on dishes (restaurant_id);
create index on dishes (category_id);
create index on dish_ingredients (ingredient_id);         -- dish_id is covered by the PK
create index on ingredient_allergens (allergen_id);       -- ingredient_id is covered by the PK
create index on user_preferences (user_id) where is_active;
create index on user_preferences (allergen_id);
create index on user_preferences (ingredient_id);
create index on orders (user_id);
create index on orders (restaurant_id);
create index on order_items (order_id);
create index on order_items (dish_id);
create index on conversations (user_id);
create index on conversations (restaurant_id);
create index on messages (conversation_id, created_at);
create index on trends (country_id, hashtag, fetched_at desc);
create index on segment_insights (country_id);

-- Only one open cart per user
create unique index orders_one_cart_per_user on orders (user_id) where status = 'cart';

-- =========================================================
-- Helper view: allergens of each dish, derived from its ingredients
-- =========================================================
create view dish_allergens as
select distinct di.dish_id, ia.allergen_id
from dish_ingredients di
join ingredient_allergens ia on ia.ingredient_id = di.ingredient_id;
```

---

## 4. Notes for whoever builds it

- **Run order:** the DDL above is already in dependency order; run it in one go.
- **Supabase:** the backend connects with the service-role key or the direct Postgres connection string, kept in `.env`. RLS is not enabled because we use our own `users` table instead of Supabase Auth. Isolation between customers is enforced in the API layer by always filtering on the logged-in `user_id`.
- **Changing a preference:** `update user_preferences set is_active = false where id = ...;` then insert the new row. Never delete.
- **Trend growth:** compare the two most recent rows for the same `(country_id, hashtag)`.
- **Similar-customer popularity:** query `order_items` → `orders` → `users`, grouped by country, gender and age band from `birth_date`. No extra table.
- **Order currency:** copy it from the restaurant's country when the cart is created.
- **Saving the customer report (optimistic locking):** `update users set ai_profile = %s, ai_profile_version = ai_profile_version + 1 where id = %s and ai_profile_version = %s;` If 0 rows are updated, another conversation saved first: re-read the report, merge again, retry once.
- **Segment key:** `<country code>|<gender>|<age band>`, age band from `birth_date`. Users missing gender, birth date or country are not assigned a segment.

## 5. Known limitations (for the README)

- Passwords in plain text (demo only; bcrypt recommended).
- No payments, delivery addresses or restaurant branches.
- One cuisine per restaurant; menu text in one language.
- Recommendation impressions/clicks are not stored in their own table (they can go in `messages.metadata`).
