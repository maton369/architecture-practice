"""使い捨てreview環境の実process停止を、認証済みHTTP clientで観察する.

Dockerの起動/停止権限は持たず、操作者とのmarker同期だけを使う。
Cookie/CSRFはmemory内に留め、結果にはstatusだけを残す。
"""

import json
import os
import re
import time
from pathlib import Path

import httpx2


def checkpoint(directory: Path, stage: str) -> None:
    """公開markerで操作者へ待機段階を伝え、60秒以内の再開だけを受け取る."""
    (directory / "ready").write_text(stage)
    signal = directory / stage
    for _ in range(600):
        if signal.exists():
            return
        time.sleep(0.1)
    raise RuntimeError("Process review synchronization timed out")


def main() -> None:
    """通常のpasswordを使わず、review bootstrap専用の公開fixtureで接続する."""
    if os.environ.get("REVIEW_FIXTURE") != "1":
        raise RuntimeError("Disposable review environment required")
    directory = Path(".build/process-review")
    directory.mkdir(parents=True, exist_ok=False)
    results: dict[str, dict[str, int]] = {}
    with httpx2.Client(base_url="http://edge:8080", timeout=12) as client:
        page = client.get("/login")
        csrf = re.search(r'name="csrf" value="([^"]+)"', page.text)
        assert csrf is not None
        response = client.post(
            "/login",
            data={
                "csrf": csrf[1],
                "username": "a-editor",
                "password": "synthetic-review-password",
            },
            headers={"Origin": "http://127.0.0.1:18004"},
        )
        assert response.status_code == 303
        phases = (
            ("normal", {"/employees": 200, "/attendance": 200}),
            ("hr-down", {"/employees": 502, "/attendance": 200}),
            ("hr-recovered", {"/employees": 200, "/attendance": 200}),
            ("db-down", {"/employees": 503, "/attendance": 503}),
            ("db-recovered", {"/employees": 200, "/attendance": 200}),
        )
        for stage, expected in phases:
            if stage != "normal":
                checkpoint(directory, stage)
            actual = {path: client.get(path).status_code for path in expected}
            # 再接続poolの破棄/補充を待つ。復旧直後の過渡応答も別に記録する。
            if stage.endswith("recovered"):
                results[stage + "-first"] = actual
                for _ in range(20):
                    if actual == expected:
                        break
                    time.sleep(0.5)
                    actual = {path: client.get(path).status_code for path in expected}
            results[stage] = actual
            assert actual == expected, (stage, actual)
        (directory / "result.json").write_text(json.dumps(results, indent=2) + "\n")
        (directory / "ready").write_text("complete")


if __name__ == "__main__":
    main()
