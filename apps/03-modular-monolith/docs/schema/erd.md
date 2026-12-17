# 03の実schema

```mermaid
erDiagram
    catalog_products {
        TEXT tenant_id PK
        INTEGER local_id PK
        TEXT sku
        TEXT name
        TEXT category
        INTEGER price
        INTEGER archived
        INTEGER version
    }
    identity_memberships {
        TEXT username PK
        TEXT tenant_id
        TEXT role
    }
    identity_users {
        TEXT username PK
        TEXT password_hash
    }
    inventory_stock {
        TEXT tenant_id PK
        INTEGER product_id PK
        INTEGER available_quantity
        INTEGER version
    }
    orders {
        TEXT tenant_id PK
        INTEGER local_id PK
        TEXT request_key
        INTEGER product_id
        INTEGER product_version
        INTEGER quantity
        TEXT product_name
        INTEGER unit_price
        INTEGER total
        TEXT state
        INTEGER hidden
        INTEGER version
        INTEGER created_at
    }
    catalog_products ||--o{ inventory_stock : "tenantを含む所属"
    catalog_products ||--o{ orders : "tenantを含む所属"
    identity_users ||--o{ identity_memberships : "tenantを含む所属"
```

migrationを実SQLiteへ適用して生成。値やseed/hashは含めない。
