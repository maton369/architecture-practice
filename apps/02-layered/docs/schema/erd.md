# 社員名簿のER図

生成元: [migration](../../src/repository/migrations/0001_directory.sql)。手で編集せずmake erdで再生成する。

Migration SHA-256: 75cdd075b06143ea15c23e119354f6eb0e7f0425e4b98a66cfd82d99308d0ed4

```mermaid
erDiagram
    employees {
        TEXT tenant_id PK
        INTEGER local_id PK
        TEXT employee_number
        TEXT name
        TEXT department
        TEXT status
        INTEGER archived
        INTEGER version
        TEXT created_at
    }
    memberships {
        TEXT user_id PK
        TEXT tenant_id PK
        TEXT role
    }
    schema_migrations {
        INTEGER version PK
        TEXT digest
    }
    tenants {
        TEXT id PK
        TEXT name
    }
    users {
        TEXT id PK
        TEXT label
    }
    tenants ||--o{ employees : "tenant_id"
    tenants ||--o{ memberships : "tenant_id"
    users ||--o{ memberships : "user_id"
```

## SQLiteが保持するDDL

複合UNIQUE・CHECK等は図だけでは表現しきれないため、実schemaも載せる。

```sql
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

CREATE TABLE memberships (
    user_id TEXT NOT NULL REFERENCES users(id),
    tenant_id TEXT NOT NULL REFERENCES tenants(id),
    role TEXT NOT NULL CHECK (role IN ('editor', 'viewer')),
    PRIMARY KEY (user_id, tenant_id)
) STRICT;

CREATE TABLE schema_migrations (
    version INTEGER PRIMARY KEY CHECK (version = 1),
    digest TEXT NOT NULL
) STRICT;

CREATE TABLE tenants (
    id TEXT PRIMARY KEY CHECK (id IN ('A', 'B')),
    name TEXT NOT NULL
) STRICT;

CREATE TABLE users (
    id TEXT PRIMARY KEY,
    label TEXT NOT NULL
) STRICT;
```
