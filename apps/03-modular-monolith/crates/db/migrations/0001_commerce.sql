-- db::migrateが適用する03の初期schema。商品・在庫・注文の所有moduleを表す。
-- migrationだけがmoduleを跨ぐ複合FKを定義する。業務SQLへのJOIN許可ではない。
-- 新規DBの作成とseedはdbの同じtransactionで行い、既存データは消さない。

-- identity: 認証情報を業務データから分ける。所属と役割は次のtableが持つ。
CREATE TABLE IF NOT EXISTS identity_users (
    username TEXT PRIMARY KEY,
    -- NULLは初期設定前でlogin不可。設定後はsalt/計算条件を含むArgon2idのPHC値だけを保存する。
    password_hash TEXT
) STRICT;

-- identity: この教材は1usernameが1店舗・1役割へ所属する。A/Bは合成店舗に限定する。
CREATE TABLE IF NOT EXISTS identity_memberships (
    username TEXT PRIMARY KEY REFERENCES identity_users (username),
    tenant_id TEXT NOT NULL CHECK (tenant_id IN ('A', 'B')),
    role TEXT NOT NULL CHECK (role IN ('editor', 'viewer'))
) STRICT;

-- catalog: 現在の商品情報を持つ。販売停止しても注文から参照される行は残す。
CREATE TABLE IF NOT EXISTS catalog_products (
    tenant_id TEXT NOT NULL CHECK (tenant_id IN ('A', 'B')),
    local_id INTEGER NOT NULL CHECK (local_id > 0),
    sku TEXT NOT NULL CHECK (length(sku) BETWEEN 1 AND 20),
    name TEXT NOT NULL CHECK (length(name) BETWEEN 1 AND 100),
    category TEXT NOT NULL CHECK (length(category) BETWEEN 1 AND 40),
    -- 単価は整数円。注文時点の価格はordersへ複写し、後の編集で履歴を変えない。
    price INTEGER NOT NULL CHECK (price BETWEEN 1 AND 1000000),
    archived INTEGER NOT NULL DEFAULT 0 CHECK (archived IN (0, 1)),
    -- 楽観的排他制御の比較に使い、古い画面からの上書きを拒否する。
    version INTEGER NOT NULL DEFAULT 1 CHECK (version > 0),

    -- local_id/SKUは店舗内で一意。別店舗で同じ値を使える。
    PRIMARY KEY (tenant_id, local_id),
    UNIQUE (tenant_id, sku)
) STRICT;

-- inventory: 商品1件に対応する引当可能数。商品とは独立したversionで補正の競合を検出する。
CREATE TABLE IF NOT EXISTS inventory_stock (
    tenant_id TEXT NOT NULL,
    product_id INTEGER NOT NULL,
    available_quantity INTEGER NOT NULL CHECK (available_quantity BETWEEN 0 AND 10000),
    version INTEGER NOT NULL DEFAULT 1 CHECK (version > 0),

    PRIMARY KEY (tenant_id, product_id),
    -- tenantを含む関連だけを許し、別店舗の商品へ在庫を結び付けない。
    FOREIGN KEY (tenant_id, product_id) REFERENCES catalog_products (tenant_id, local_id)
) STRICT;

-- orders: 受注時のsnapshotと冪等記録を持つ。在庫との同時確定はapplicationの同じTxが担う。
CREATE TABLE IF NOT EXISTS orders (
    tenant_id TEXT NOT NULL,
    local_id INTEGER NOT NULL CHECK (local_id > 0),
    -- 再送を同じ注文へ戻すkey。取消し/履歴非表示の後も教材のdestroyまで保持する。
    request_key TEXT NOT NULL CHECK (length(request_key) BETWEEN 1 AND 64),
    product_id INTEGER NOT NULL,
    -- 再送時の入力照合に使う、注文で提示された商品version。
    product_version INTEGER NOT NULL CHECK (product_version > 0),
    quantity INTEGER NOT NULL CHECK (quantity BETWEEN 1 AND 99),
    -- 商品名・整数円の単価/合計は受注時点の値。現在の商品から再計算しない。
    product_name TEXT NOT NULL,
    unit_price INTEGER NOT NULL CHECK (unit_price BETWEEN 1 AND 1000000),
    total INTEGER NOT NULL CHECK (total = unit_price * quantity),
    state TEXT NOT NULL DEFAULT 'ordered' CHECK (state IN ('ordered', 'cancelled')),
    -- 未取消しの注文は隠せない。非表示にしても行を削除せず、再送時の二重引当を防ぐ。
    hidden INTEGER NOT NULL DEFAULT 0 CHECK (
        hidden IN (0, 1)
        AND (hidden = 0 OR state = 'cancelled')
    ),
    version INTEGER NOT NULL DEFAULT 1 CHECK (version > 0),
    -- applicationが与えるUnix秒。表示順と履歴照会に使う。
    created_at INTEGER NOT NULL,

    PRIMARY KEY (tenant_id, local_id),
    UNIQUE (tenant_id, request_key),
    -- 同じ商品IDが他店舗にもあるため、tenantを含めて注文の所属を固定する。
    FOREIGN KEY (tenant_id, product_id) REFERENCES catalog_products (tenant_id, local_id)
) STRICT;

-- db::migrateの対応版。今回の整形・説明の変更でschema版は進めない。
PRAGMA user_version = 1;
