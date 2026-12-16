# 操作・故障・変更の演習

合成データだけを使う。結果は[exercise-log](exercise-log.md)へ「自分で確認した内容」を追記する。自動試験の結果を本人の操作/理解欄へ転記しない。

## 1. 正常操作と層の説明

1. `make up`後、会社Aのeditorを選び、登録→検索→詳細→氏名/部署変更を行う。
2. 2つのタブで同じ社員を開き、片方の保存後にもう一方を保存する。409と成功値保持を確認する。
3. 退職→部署変更拒否→論理削除→削除中filter→復元を行う。復元後は退職のままで、復職は別操作と説明する。
4. 会社Bへ切替え同じlocal ID=1が別内容になること、AからB専用ID=900が404になることを確認する。viewerはreadだけ可能。
5. 1操作についてHTTP入口→session/CSRF→service→SQL→応答を5〜8地点で説明し、どこが認可/業務/原子性を担当するか分ける。

## 2. 保存・撤収・故障

`make down`→`make up`で登録が残ることを確認。停止後backup、編集、停止後restoreでsnapshot時点に戻す。read-only演習と回復は[debugging](debugging.md)に従う。全データを失ってよいと判断してから`make destroy`→`make up`し、seedへ戻ることを確認する。01や別サービスのvolumeを削除しない。

## 3. AIを使わない変更

変更用branchで行い、仕様→失敗する試験→実装→`make check`の順を守る。

- 部署検索へ前方一致の選択肢を追加し、既定の完全一致は維持する。[入力契約](../src/contracts/employee.ts)、画面、repositoryのfilter、HTTP/実DB試験を調べる。serviceが共通query schemaを通すだけで済むか、業務判断の追加が必要かを説明し、形式のためだけに全層を変更しない。
- 別演習として「退職者の氏名訂正も禁止」に変える。まず要件と拒否試験を更新し、serviceのpolicyとUIのreadonly案内を直す。SQLのtenant/version条件が維持されることを確認する。元の教材仕様とは別の変更として記録する。
- presentationへrepositoryの直接importを仮に加え、`make lint`が拒否することを確認して戻す。named helperのTSDocを外す演習でも同様に拒否を確認する。disableで通さない。

完了時は変えた関数、呼出元/先、変更不要だった層、壊してはいけない不変条件、試験の証拠を説明する。本人の説明・変更が未確認ならTier 1全体は完了にしない。
