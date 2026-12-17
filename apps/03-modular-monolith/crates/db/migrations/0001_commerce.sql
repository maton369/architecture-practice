-- migrationだけがmoduleを跨ぐ複合FKを定義する。業務SQLへのJOIN許可ではない。
CREATE TABLE IF NOT EXISTS identity_users (
    username TEXT PRIMARY KEY,
    password_hash TEXT
) STRICT;
CREATE TABLE IF NOT EXISTS identity_memberships (
    username TEXT PRIMARY KEY REFERENCES identity_users(username),
    tenant_id TEXT NOT NULL CHECK (tenant_id IN ('A','B')),
    role TEXT NOT NULL CHECK (role IN ('editor','viewer'))
) STRICT;
CREATE TABLE IF NOT EXISTS catalog_products (
    tenant_id TEXT NOT NULL CHECK (tenant_id IN ('A','B')),
    local_id INTEGER NOT NULL CHECK (local_id > 0),
    sku TEXT NOT NULL CHECK (length(sku) BETWEEN 1 AND 20),
    name TEXT NOT NULL CHECK (length(name) BETWEEN 1 AND 100),
    category TEXT NOT NULL CHECK (length(category) BETWEEN 1 AND 40),
    price INTEGER NOT NULL CHECK (price BETWEEN 1 AND 1000000),
    archived INTEGER NOT NULL DEFAULT 0 CHECK (archived IN (0,1)),
    version INTEGER NOT NULL DEFAULT 1 CHECK (version > 0),
    PRIMARY KEY (tenant_id, local_id),
    UNIQUE (tenant_id, sku)
) STRICT;
CREATE TABLE IF NOT EXISTS inventory_stock (
    tenant_id TEXT NOT NULL,
    product_id INTEGER NOT NULL,
    available_quantity INTEGER NOT NULL CHECK (available_quantity BETWEEN 0 AND 10000),
    version INTEGER NOT NULL DEFAULT 1 CHECK (version > 0),
    PRIMARY KEY (tenant_id, product_id),
    FOREIGN KEY (tenant_id, product_id) REFERENCES catalog_products(tenant_id, local_id)
) STRICT;
CREATE TABLE IF NOT EXISTS orders (
    tenant_id TEXT NOT NULL,
    local_id INTEGER NOT NULL CHECK (local_id > 0),
    request_key TEXT NOT NULL CHECK (length(request_key) BETWEEN 1 AND 64),
    product_id INTEGER NOT NULL,
    product_version INTEGER NOT NULL CHECK (product_version > 0),
    quantity INTEGER NOT NULL CHECK (quantity BETWEEN 1 AND 99),
    product_name TEXT NOT NULL,
    unit_price INTEGER NOT NULL CHECK (unit_price BETWEEN 1 AND 1000000),
    total INTEGER NOT NULL CHECK (total = unit_price * quantity),
    state TEXT NOT NULL DEFAULT 'ordered' CHECK (state IN ('ordered','cancelled')),
    hidden INTEGER NOT NULL DEFAULT 0 CHECK (hidden IN (0,1) AND (hidden = 0 OR state = 'cancelled')),
    version INTEGER NOT NULL DEFAULT 1 CHECK (version > 0),
    created_at INTEGER NOT NULL,
    PRIMARY KEY (tenant_id, local_id),
    UNIQUE (tenant_id, request_key),
    FOREIGN KEY (tenant_id, product_id) REFERENCES catalog_products(tenant_id, local_id)
) STRICT;
PRAGMA user_version = 1;
