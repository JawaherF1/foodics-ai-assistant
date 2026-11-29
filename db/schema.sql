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
