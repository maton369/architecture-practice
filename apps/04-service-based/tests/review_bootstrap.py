"""明示したreview構成の一時DBだけへ、公開の合成passwordを設定する.

このfileはproduction imageに含めない。通常volumeを持たないcompose.review.yamlの
bootstrapだけから実行し、終了時にDBとsessionを破棄する。
"""

import os

from workforce.cli import connection_string, migrate
from workforce.common.db import Database
from workforce.common.identity import Identity


def main() -> None:
    """review専用modeを要求し、通常の自動seedに固定passwordを入れない."""
    if os.environ.get("REVIEW_FIXTURE") != "1":
        raise ValueError("Disposable review mode required")
    migrate()
    database = Database(connection_string())
    try:
        auth = Identity(database)
        for username in ("a-editor", "a-viewer", "b-editor", "b-viewer"):
            auth.set_password(username, "synthetic-review-password")
    finally:
        database.close()


if __name__ == "__main__":
    main()
