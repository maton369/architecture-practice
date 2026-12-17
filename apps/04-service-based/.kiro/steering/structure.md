---
inclusion: always
---

# Structure

## ディレクトリ構成

- src/workforce/hr: 社員の登録/編集/退職/論理削除。独立ASGI app。
- src/workforce/attendance: 出勤/退勤/訂正/履歴無効化。独立ASGI app。
- src/workforce/common: pool、identity、HTTPの小さい共通基盤。業務serviceの相互呼出しを作らない。
- migrations: 共有schemaの正本。業務SQLは所有serviceに置く。
- templates/static: SSRと同originのCSS。CDNやJavaScript frameworkを追加しない。
- tests/scripts: 実PG/HTTP/競合/型/境界とschema同期。
- docs: kickoff/ADR/図/Code Tour/故障・変更・検証記録。

## 命名と規約

Pythonの全first-party module/class/named function/method/test/helperへ日本語Google docstringを付ける。Pydantic/型検査と実入力検証を区別する。SQLは固定文＋値引数、tenant/roleは認証済みsession由来、ロック順はemployee→attendance。shared DBの論理所有はimport/SQL検査で確認し、DB roleだけによるサービス間隔離とは呼ばない。
