# 本人が行う演習

AIの試験成功と、本人の理解/操作は別に記録する。[共通G01〜G06](../../../docs/TENANCY.md)と[共通Tier 1](../../../docs/QUALITY_TIER1.md)も適用する。

1. Dockerで構築・password初期化・loginし、商品登録→検索→編集→在庫補正→販売停止を行う。販売停止前後もSKUが再利用できない理由をコードで示す。
2. 1個注文し、HTTP→Auth→Commerce→uow→3つのApi→所有storeの順に説明する。確定時の名前/単価を編集後の現在商品と比べる。
3. 同key/同payloadと、同key/異payloadを試す。在庫を二重に減らさず、履歴非表示後もkeyが残る理由を説明する。取消しを再送して在庫が一度だけ戻ることを確かめる。
4. testの在庫減算後故障と、独立2接続/在庫1の同時注文を実行する。何をmockにせず、どのTxでrollbackしているかを指す。
5. a-viewerで更新を試し、logout→b-editorへ切り替える。同じIDとB専用IDを比べ、Cookie/field/URLのtenantを書き換えても権限にならないことを確認する。
6. private store importとScope持出しのcompiler fixtureを読み、失敗理由を説明する。商品内部の変更と公開在庫契約の変更で、変更が届く範囲を比べる。
7. checkpoint、停止、backup、故障、rollback/restore、destroy後のseed再生成を行う。imageとDBの巻戻しを混同しない。

本人の説明・AIなしの小変更・所要時間/感想は未確認。観測後にexercise-logへ本人の言葉で残す。
