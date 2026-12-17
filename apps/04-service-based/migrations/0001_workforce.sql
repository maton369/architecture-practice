-- HR/Attendanceが共有するschema。migrationだけがmoduleを跨ぐ制約を定義する。
-- 共有DBの列・lock順・session仕様は、独立配置しても調整が必要な契約である。

CREATE TABLE schema_migrations (
    version INTEGER PRIMARY KEY,
    digest TEXT NOT NULL
);

-- identity: NULLのpasswordは未初期化。設定後はsaltを含むArgon2id PHCだけを保存する。
CREATE TABLE users (
    username TEXT PRIMARY KEY,
    password_hash TEXT
);

CREATE TABLE memberships (
    username TEXT PRIMARY KEY REFERENCES users (username),
    tenant_id TEXT NOT NULL CHECK (tenant_id IN ('A', 'B')),
    role TEXT NOT NULL CHECK (role IN ('editor', 'viewer'))
);

-- 生のsession IDを保存せず、照合用SHA-256をkeyにする。NULLのusernameはlogin前。
CREATE TABLE sessions (
    id_hash TEXT PRIMARY KEY,
    csrf TEXT NOT NULL,
    username TEXT REFERENCES users (username),
    expires_at TIMESTAMPTZ NOT NULL
);

-- HRが書込を所有する。退職/論理削除しても勤怠履歴の参照を残す。
CREATE TABLE employees (
    tenant_id TEXT NOT NULL CHECK (tenant_id IN ('A', 'B')),
    local_id INTEGER NOT NULL CHECK (local_id > 0),
    number TEXT NOT NULL CHECK (length(number) BETWEEN 1 AND 20),
    name TEXT NOT NULL CHECK (length(name) BETWEEN 1 AND 100),
    department TEXT NOT NULL CHECK (length(department) BETWEEN 1 AND 80),
    status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'retired')),
    archived BOOLEAN NOT NULL DEFAULT FALSE,
    version INTEGER NOT NULL DEFAULT 1 CHECK (version > 0),

    PRIMARY KEY (tenant_id, local_id),
    UNIQUE (tenant_id, number),
    CHECK (NOT archived OR status = 'retired')
);

-- Attendanceが書込を所有する。時刻はUTCの瞬間として保存し、JSTへの表示はHTTPで行う。
CREATE TABLE attendance (
    tenant_id TEXT NOT NULL,
    local_id INTEGER NOT NULL CHECK (local_id > 0),
    employee_id INTEGER NOT NULL,
    started_at TIMESTAMPTZ NOT NULL,
    -- NULLは未終了。無効化は終了後だけにし、進行中の打刻を黙って消さない。
    ended_at TIMESTAMPTZ,
    voided BOOLEAN NOT NULL DEFAULT FALSE,
    version INTEGER NOT NULL DEFAULT 1 CHECK (version > 0),

    PRIMARY KEY (tenant_id, local_id),
    FOREIGN KEY (tenant_id, employee_id) REFERENCES employees (tenant_id, local_id),
    CHECK (NOT voided OR ended_at IS NOT NULL),
    CHECK (
        ended_at IS NULL
        OR (ended_at > started_at AND ended_at <= started_at + INTERVAL '24 hours')
    )
);

-- アプリの事前確認だけへ依存せず、並行した二重出勤をDBでも拒否する。
CREATE UNIQUE INDEX attendance_one_open
ON attendance (tenant_id, employee_id)
WHERE ended_at IS NULL;

CREATE INDEX employees_tenant_name ON employees (tenant_id, name, local_id);
CREATE INDEX attendance_tenant_date ON attendance (tenant_id, started_at, local_id);
