# 02 kickoff：SNSで直近の声を調べる方法

調査日: 2026-12-15（JST）。目的: 02レイヤード社員名簿の開発に向け、SNSの直近投稿を、ブラウザー自動操作・有料契約・認証情報の追加なしで参照できるか確認する。需要検証やドメイン変更は行わない。

費用方針: 同日のユーザー指示により、このrepoでは[追加課金0円](README.md)。有料調査を投資候補とするSkillsの一般手順を、このrepoへ適用して契約・課金しない。02の要件案は引き続きレビュー待ち。

## 結論

**一部は可能。ただし「直近の公開投稿を取得できる」と「対象の当事者の声が十分集まる」は別。** Mastodonの公開タグtimelineは今回HTTP 200で5件を取得でき、2026-12-15の投稿を含んだ。Blueskyの投稿検索はHTTP 403で停止。XとRedditのAPIは新たに認証・費用・利用承認の設定をしない。Web検索で見つかった過去のReddit議論は補助材料とし、リアルタイムの声とは呼ばない。

今回の直近サンプル5件は、ニュース紹介2件・営業投稿2件・自作プロジェクトの技術紹介1件だった。これは今回の内容分類で、投稿者の全活動を分類したものではない。02の要件を変更する根拠として採用した当事者の困りごとは**0件**。投稿取得の可能性を確認しただけで、肯定・否定の多数派、需要、技術の普及率を示していない。

## 手段の比較

| 手段 | 取得・検索の範囲 | 今回の確認 | 02での扱い |
| --- | --- | --- | --- |
| 検索エンジンで公開SNSを検索 | インデックスに入ったページ。期間指定があっても公開日時の再確認が必要 | Redditの結果は取得できたが、直近30日として確認できる議論は得られなかった | 過去の議論として使用。検索時刻を投稿時刻の代わりにしない |
| Mastodon公開タグtimeline | 問合せ先serverが知っている公開投稿。全Fediverseの全文検索ではない | mastodon.socialのsoftwarearchitectureタグを1回取得しHTTP 200、5件 | 無料・認証不要で利用できるinstanceの限定サンプル。今回採用する既定手段 |
| Mastodon全文検索 | serverの検索backend・設定と認証に依存。未認証の全文検索には制限 | [公式search仕様](https://docs.joinmastodon.org/methods/search/)を確認。全文検索の実測はしていない | 匿名tag取得と同じ能力とは扱わない |
| Bluesky投稿検索 | AppViewの投稿検索。認証なしで常に使えるという前提は置けない | public.api.bsky.appの通常のsearchPostsへ1回要求し403 | 未取得。表記変更・proxy等で制限を回避しない |
| X API | recent searchは直近7日、archive検索は別endpoint | [公式search](https://docs.x.com/x-api/posts/search/introduction)・[recent endpoint](https://docs.x.com/x-api/posts/search-recent-posts)・[従量課金](https://docs.x.com/x-api/getting-started/pricing)を確認。API実行なし | 現状の無料・設定追加なしの調査には使わない。課金契約やtokenを作成しない |
| Reddit Data API | 公式の利用承認・認証条件に従うAPI | [アクセス案内](https://support.reddithelp.com/hc/en-us/articles/14945211791892-Developer-Platform-Accessing-Reddit-Data)を確認。API実行なし | 正規の新規設定なしには導入しない。既存の公開Web検索・取得だけを使用 |
| 接続プラグイン | providerごとの機能・接続に依存 | 検索したカタログ範囲では、設定追加なしで今回必要な公開投稿の横断検索を行うものを確認できなかった | 導入なし。結果は網羅的な全プラグイン一覧ではない。ブランド分析・投稿用の機能を公開投稿検索とみなさない |

Mastodonのtagは[公式timeline仕様](https://docs.joinmastodon.org/methods/timelines/)でpublicとされるが、公開previewを無効にしたinstanceではtokenが必要になる。今回の1serverの200を、すべてのserverの保証にしない。検索機能の範囲は[公開データの説明](https://docs.joinmastodon.org/client/public/)でも照合した。継続的なstreaming・全件取得・欠落のない収集・遅延の保証は検証していない。

## 実行記録

読み取り専用HTTPを各endpointへ1回ずつ実行。認証header、cookie、API keyは送っていない。User-Agentは調査用の名前を明示し、login済みbrowser・profile・proxyは使っていない。応答本文の一部を少数の投稿の要約に使い、取得したHTMLやcodeは実行していない。

| 対象 | 取得開始時刻（JST） | 要求 | 結果 |
| --- | --- | --- | --- |
| Bluesky | 2026-12-15 14:03:24 | q=layered architecture、sort=latest、since=2026-11-15T00:00:00Z、limit=3のsearchPosts | 403。投稿0件としてではなくアクセス不可として記録 |
| Mastodon | 2026-12-15 14:03:26 | 公開tag softwarearchitecture、limit=5 | 200。応答5件。serverのscopeに限る |

endpoint:

- [Blueskyへの要求](https://public.api.bsky.app/xrpc/app.bsky.feed.searchPosts?q=layered+architecture&sort=latest&since=2026-11-15T00%3A00%3A00Z&limit=3)
- [Mastodonへの要求](https://mastodon.social/api/v1/timelines/tag/softwarearchitecture?limit=5)

上のURLは再取得時に内容・結果が変わる。ここに記したのは今回の観測で、検索エンジンのfetchツールではこれらのAPI応答を読めなかったため、同じ通常のHTTPS要求をローカルのread-only取得で確認した。APIの403は別の表記や経路で再試行していない。

## 今回取得できた直近投稿

本文は転載せず、日時・URL・要旨と採否だけを残す。以下の日時はAPIのcreated_atをJSTへ変換したもの。取得時刻とは区別し、投稿と取得の差をAPIの取り込み遅延と解釈しない。外部記事の技術的主張はこの調査では検証していない。

| 公開日時（JST） | 投稿・要旨 | 今回の分類 | 02への採否 |
| --- | --- | --- | --- |
| 2026-12-15 09:27:03 | [InfoQ](https://techhub.social/@infoq/117787487354638222): architectureを機械可読な定義で扱う記事の紹介 | ニュース紹介 | 不採用。02の利用者の困りごとの報告ではなく、新しい管理基盤の導入理由にしない |
| 2026-12-15 06:00:05 | [Nexstella](https://mastodon.social/@nexstella/117786673515938738): 設計と実装を結びつける開発支援の案内 | 営業投稿 | 不採用。サービスの宣伝を、独立した実践者の評価と扱わない |
| 2026-12-15 02:31:05 | [InfoQ](https://techhub.social/@infoq/117785851664039623): MCP gatewayの記事紹介 | ニュース紹介 | 不採用。今回の名簿・閉じた3層の対象外 |
| 2026-12-14 06:00:07 | [Nexstella](https://mastodon.social/@nexstella/117781011315831930): 小規模チームの設計レビューに関する問いと相談案内 | 営業投稿 | 不採用。自発的な利用者調査の回答ではない |
| 2026-12-14 00:31:57 | [TypeRoof開発者](https://post.lurk.org/@graphicore/117779720948426381): 自作プロジェクトの技術説明文書を紹介 | 当事者による自作紹介 | 不採用。本人の紹介ではあるが、02の層分割・社員名簿の課題に直接対応しない |

## 公開Web検索で見つかった過去の議論

`layered architecture site:reddit.com/r/golang`、`レイヤード site:x.com`、`layered architecture site:bsky.app`、`layered architecture site:mastodon.social`を直近30日の指定で調べた。しかし検索結果に古いページも含まれたため、期間指定だけで鮮度を判定しない。以下の投稿の正確な公開日は今回確定できておらず、直近投稿として採用しない。

| 出典 | 読み取れる論点 | 02で確かめること |
| --- | --- | --- |
| [What layering organization are you using, if any?](https://www.reddit.com/r/golang/comments/1qnf3c9/what_layering_organization_are_you_using_if_any/) / r/golang、複数投稿者、公開日未確定 | 2〜3層を支持する意見と、domainごとにまとめる意見、interfaceの使い方が混在 | 層による責務分離とfeature/domainによる変更単位は別軸。03・13等との比較を残す |
| [Repository pattern in Go service](https://www.reddit.com/r/golang/comments/1sl2072/repository_pattern_in_go_service/) / r/golang、複数投稿者、公開日未確定 | serviceとrepositoryが同じ処理を転送するだけになること、Txの扱いに関する懸念 | serviceの退職・部署変更の判断と、repositoryのtenant/version条件付き保存を別の責務として設計・検査する |

意見は設計上の問いを作る補助材料で、多数派・性能・Goの唯一の正解として扱わない。投稿者が述べていない企業採用や改善数値も補わない。

## 一次資料との照合

- Martin Fowler『[Presentation Domain Data Layering](https://martinfowler.com/bliki/PresentationDomainDataLayering.html)』、公開日未特定、2026-12-15本文確認。presentation・業務ロジック・データアクセスを分ける目的、各層に集中して考える利点と層をまたぐ変更を確認。厳密に本教材と同じ実装をした企業の証明ではない。
- Go公式『[Organizing a Go module](https://go.dev/doc/modules/layout)』、更新型資料、2026-12-15本文確認。internalやcmdを含む構成の説明を参照。Goが単一のlayered layoutを公式推奨しているとは書かない。
- Mastodon公式『[timelines API methods](https://docs.joinmastodon.org/methods/timelines/)』『[search API methods](https://docs.joinmastodon.org/methods/search/)』『[Playing with public data](https://docs.joinmastodon.org/client/public/)』、更新型資料、2026-12-15本文確認。
- X公式『[Search Posts](https://docs.x.com/x-api/posts/search/introduction)』『[Search Recent Posts](https://docs.x.com/x-api/posts/search-recent-posts)』『[pricing and credits](https://docs.x.com/x-api/getting-started/pricing)』、更新型資料、2026-12-15本文確認。個別の課金単価や無料枠の保証値は転載しない。
- Reddit Help『[Developer Platform & Accessing Reddit Data](https://support.reddithelp.com/hc/en-us/articles/14945211791892-Developer-Platform-Accessing-Reddit-Data)』、更新型資料、2026-12-15本文確認。Data APIの新規導入は行わない。

## 以降のkickoffで使う方法

1. 実装・保守・学習の具体的な問いと検索語を決める。今回は「層の責務」「転送だけのservice」「tenantとTxの境界」。需要検証の質問にすり替えない。
2. 公開Web検索は発見に使い、取得できる公開SNS APIを少数件だけ読む。公開日時、取得日時、検索語、期間、server/scope、取得方法を記録する。
3. 重複、ニュース紹介、営業、botらしい繰返しを当事者の体験談から分け、botであることが未確認なら断定しない。反対意見・小規模な例も探す。
4. 401/403/429・取得失敗を0件に置き換えず、失敗と記録する。全体傾向・代表性・最新性・網羅性を保証しない。今回取得できた語とinstanceだけに結論を限定する。
5. 実装判断は公式仕様・既存計画・再現試験で裏付ける。SNSの投稿だけで依存を増やしたり、ドメイン・認可・整合性の要件を変えたりしない。

継続収集・常駐monitor・MCP server・新しい収集packageは作らない。今回の経路で十分な声が集まらない場合は未確認と残し、公開範囲や認証を回避せず、既存の確認済み要件で開発を進める。
