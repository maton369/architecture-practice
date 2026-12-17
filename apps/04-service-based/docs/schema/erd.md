# 04の実schema

```mermaid
erDiagram
    attendance {
        text tenant_id
        integer local_id
        integer employee_id
        timestamp_with_time_zone started_at
        timestamp_with_time_zone ended_at
        boolean voided
        integer version
    }
    employees {
        text tenant_id
        integer local_id
        text number
        text name
        text department
        text status
        boolean archived
        integer version
    }
    memberships {
        text username
        text tenant_id
        text role
    }
    schema_migrations {
        integer version
        text digest
    }
    sessions {
        text id_hash
        text csrf
        text username
        timestamp_with_time_zone expires_at
    }
    users {
        text username
        text password_hash
    }
    employees ||..o{ attendance : "所属"
    users ||--o| memberships : "所属"
    users |o..o{ sessions : "所属"
```

PostgreSQL catalogから生成。値は含めない。実線はFK列が子のPKに含まれる関係、点線はそれ以外。端点はNULL許可と一意制約から生成する。
