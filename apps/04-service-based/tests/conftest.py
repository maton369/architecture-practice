"""通常DBを受け取らず、試験ごとに専用schemaとpoolを作って破棄する."""

import os
import secrets
from collections.abc import Iterator

import psycopg
import pytest
from psycopg import sql

from workforce.common.db import Database


@pytest.fixture
def database() -> Iterator[Database]:
    """専用lab_test DBだけへ接続し、並行試験のデータをschemaで分離する."""
    dsn = os.environ["TEST_DATABASE_URL"]
    if psycopg.conninfo.conninfo_to_dict(dsn).get("dbname") != "lab_test":
        raise RuntimeError("Tests require the disposable lab_test database")
    schema = "case_" + secrets.token_hex(8)
    with psycopg.connect(dsn, autocommit=True) as admin:
        admin.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))
    db = Database(dsn, schema=schema)
    try:
        db.initialize()
        yield db
    finally:
        db.close()
        with psycopg.connect(dsn, autocommit=True) as admin:
            admin.execute(
                sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema))
            )
