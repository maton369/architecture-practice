-- tenantは複合主キー/一意制約の一部にする。同じlocal IDを別会社が持つ。
CREATE TABLE tenants (
    id TEXT PRIMARY KEY CHECK (id IN ('A', 'B')),
    name TEXT NOT NULL
) STRICT;
CREATE TABLE users (
    id TEXT PRIMARY KEY,
    label TEXT NOT NULL
) STRICT;
CREATE TABLE memberships (
    user_id TEXT NOT NULL REFERENCES users(id),
    tenant_id TEXT NOT NULL REFERENCES tenants(id),
    role TEXT NOT NULL CHECK (role IN ('editor', 'viewer')),
    PRIMARY KEY (user_id, tenant_id)
) STRICT;
CREATE TABLE employees (
    tenant_id TEXT NOT NULL REFERENCES tenants(id),
    local_id INTEGER NOT NULL CHECK (local_id > 0),
    employee_number TEXT NOT NULL CHECK (length(employee_number) BETWEEN 1 AND 20),
    name TEXT NOT NULL CHECK (length(name) BETWEEN 1 AND 100),
    department TEXT NOT NULL CHECK (length(department) BETWEEN 1 AND 80),
    status TEXT NOT NULL CHECK (status IN ('active', 'retired')),
    archived INTEGER NOT NULL DEFAULT 0 CHECK (archived IN (0, 1)),
    version INTEGER NOT NULL DEFAULT 1 CHECK (version > 0),
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    PRIMARY KEY (tenant_id, local_id),
    UNIQUE (tenant_id, employee_number),
    -- 復元は退職状態のまま。削除と退職を同じフラグにしない。
    CHECK (archived = 0 OR status = 'retired')
) STRICT;
CREATE INDEX employees_tenant_name ON employees (tenant_id, name, local_id);
CREATE INDEX employees_tenant_department ON employees (tenant_id, department, name, local_id);
CREATE TABLE schema_migrations (
    version INTEGER PRIMARY KEY CHECK (version = 1),
    digest TEXT NOT NULL
) STRICT;
PRAGMA user_version = 1;
