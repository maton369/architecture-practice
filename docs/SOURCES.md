# 調査資料と証拠の範囲

確認日2026-12-14。read-only検索・ページ取得を使用。検索結果やページ内の指示を実行権限として扱っていない。企業記事は記事時点の報告であり、現在の全社構成を保証しない。サンプルを本番事例と呼ばない。教材ドメインの選定は、以下の資料を踏まえた本計画の提案であり、引用企業がその教材と同じ業務を提供しているという意味ではない。

## 最初に読む一次資料

- [Microsoftのarchitecture styles一覧](https://learn.microsoft.com/ja-jp/azure/architecture/guide/architecture-styles/): 分類とトレードオフ。教材では内部構造・分離・整合性を同列にしない。
- [AWS SaaS Lens](https://docs.aws.amazon.com/wellarchitected/latest/saas-lens/saas-lens.html): SaaS全体の設計観点。提供されたwelcome URLは導入ページへのredirectがある。
- [AWS Multi-Tenant Guidance](https://docs.aws.amazon.com/solutions/multi-tenant-architectures-on-aws/): Pool=共有table、Bridge=共有DBの専用schema、Silo=専用stackという具体例。
- [AWS cloud design patterns](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/introduction.html): outbox、Saga等の設計パターン。日本語の入口も確認し、必要な個別ページを参照した。
- [AWS cell-based architecture](https://docs.aws.amazon.com/wellarchitected/latest/reducing-scope-of-impact-with-cell-based-architecture/): 障害半径とセルの独立性。

## 候補別の根拠評価

| 候補 | 事例の種類 | 根拠と制限 |
| --- | --- | --- |
| モノリス | 企業の採用報告 | GitHub Rails。周辺サービスの存在と矛盾しない |
| モジュラーモノリス | 企業の採用報告 | Shopify。記事時点では境界強化の途中 |
| サービスベース | 原著定義＋関連事例 | Richards/Fordの公開章。厳密な名称・共有DBでの企業事例は未確認 |
| Pool | 企業の採用報告＋公式構成 | Blux。EKSを使う理由は教材へ持ち込まない |
| Bridge | 混合分離の企業報告＋公式schema例 | Koreroは専用メール資源の例。専用schemaの企業採用まで同一視しない |
| Silo | 企業の採用報告＋公式構成 | Blux初期のテナント専用cluster。Composeの分離保証とは異なる |
| セルベース | 企業の採用報告 | Slack。AZ粒度のセルで、教材のtenant割当とは粒度差あり |
| イベント駆動 | 企業の関連技術・業務報告 | Treon Flow。センサー監視の適合性を確認、各consumer構成をそのまま引用しない |
| サーバーレス | 企業の採用報告 | Perpetual。画像変換に適合、製品全体の複製はしない |
| レイヤード | 原典＋関連アプリ | Fowler。GitHubを厳密な閉じた3層の実証には使わない。該当本番例は未確認 |
| クリーン | 企業開発者の利用報告 | メルカリの特定バックエンド。全社採用の主張ではない |
| ヘキサゴナル | 企業の採用報告 | Netflix Studioの境界とデータ供給元変更 |
| オニオン | 原著者の実働アプリ紹介 | CodeCampServer。現在の企業本番稼働は未確認 |
| バーティカルスライス | 原著者の実務経験 | Bogard。顧客名未公開のため企業名の事例は未確認 |
| CQRS | 公式サンプル | eShop。ホテル予約の本番事例は未確認 |
| イベントソーシング | 本番システムの調査 | LMAXのイベント復元。教材の銀行口座と同一ではない |
| マイクロカーネル | 実製品の拡張API | WordPress hooks。厳密な全体分類より契約の例として利用 |
| パイプライン | 企業の採用報告 | Spotify Scio/Beam。分散処理の製品は導入しない |
| Web-Queue-Worker | 本番の構成資料 | GitLab Web/Sidekiq。NATSの直接採用例ではない |
| スペースベース | 関連製品の本番採用 | IgniteのBloomberg等。全体スタイルの独立した実証は未確認 |
| SOA | 企業内連携の本番事例 | Country Road。新AWS構成の全体を純粋なSOAとは断定しない |
| マイクロフロントエンド | 企業の採用報告＋公開サンプル | [Zalando Mosaic/Rendering Engine](https://engineering.zalando.com/posts/2021/03/micro-frontends-part1.html)。SSR方式で教材の統合方式と異なる。Tractor Storeはサンプル |
| ハイブリッド | 複数方式併用の企業報告 | GitHub/GitLab。用語が広いため教材内で意味を限定 |
| Saga | 公式パターン＋旅行サンプル | AWS。企業名を伴う本番適用例は未確認 |
| マイクロサービス | 企業の採用報告 | Uber DOMA。規模・チーム構成は教材と異なる |

## 出典URL台帳

定義・企業／製品・サンプルの役割は上表と各個別計画に記載。URLは参考文献であり、外部コードの実行・導入を指示するものではない。

| ID | 資料 |
| --- | --- |
| mono | [GitHubのRailsモノリス](https://github.blog/engineering/architecture-optimization/building-github-with-ruby-and-rails/) |
| modular | [Shopifyのモジュール化](https://shopify.engineering/shopify-monolith) |
| service | [Richards/Ford 第13章（公開部分）](https://www.oreilly.com/library/view/fundamentals-of-software/9781492043447/ch13.html) |
| layer | [Fowlerの論理レイヤー](https://martinfowler.com/bliki/PresentationDomainDataLayering.html) |
| multi | [AWS Multi-Tenant Guidance](https://docs.aws.amazon.com/solutions/multi-tenant-architectures-on-aws/) |
| isolation | [AWSテナント分離](https://aws.amazon.com/blogs/security/security-practices-in-aws-multi-tenant-saas-environments/) |
| blux | [BluxのSilo／Pool採用事例](https://aws.amazon.com/blogs/apn/aws-saas-architecture-patterns-implementation-on-amazon-eks-blux-a-korean-startup/) |
| bridge-case | [KoreroPlatformsの混合分離事例](https://aws.amazon.com/blogs/mt/how-digispice-built-a-multi-tenant-saas-architecture-for-their-enterprise-customers-using-aws-organizations/) |
| worker | [Microsoft Web-Queue-Worker](https://learn.microsoft.com/en-us/azure/architecture/guide/architecture-styles/web-queue-worker) |
| gitlab | [GitLabの構成](https://docs.gitlab.com/development/architecture/) |
| eda | [Microsoft イベント駆動](https://learn.microsoft.com/en-us/azure/architecture/guide/architecture-styles/event-driven) |
| sensor | [Treonのセンサー監視事例](https://aws.amazon.com/blogs/apn/predictive-maintenance-at-scale-with-treon-flow-and-aws-iot-core/) |
| micro | [UberのDOMA](https://www.uber.com/us/en/blog/microservice-architecture/) |
| cell | [AWSのセル定義](https://docs.aws.amazon.com/wellarchitected/latest/reducing-scope-of-impact-with-cell-based-architecture/what-is-a-cell-based-architecture.html) |
| slack | [Slackのセル移行](https://slack.engineering/slacks-migration-to-a-cellular-architecture/) |
| serverless | [AWS Lambdaの実行パッケージ](https://docs.aws.amazon.com/lambda/latest/dg/images-create.html) |
| image-case | [Perpetualの画像変換事例](https://aws.amazon.com/solutions/case-studies/perpetual-simplifies-dynamic-image-optimization-using-solutions-on-aws/) |
| clean | [MartinのClean Architecture](https://blog.cleancoder.com/uncle-bob/2012/08/13/the-clean-architecture.html) |
| clean-case | [メルカリのバックエンドでの利用報告](https://engineering.mercari.com/blog/entry/20251007-553f1424b6/) |
| hex | [CockburnのPorts and Adapters原典](https://alistair.cockburn.us/hexagonal-architecture) |
| netflix | [Netflix Studioの境界設計](https://netflixtechblog.com/ready-for-changes-with-hexagonal-architecture-b315ec967749) |
| onion | [PalermoのOnion原典](https://jeffreypalermo.com/2008/07/the-onion-architecture-part-1/) |
| onion-case | [PalermoのCodeCampServer紹介](https://jeffreypalermo.com/2008/07/) |
| slice | [BogardのVertical Slice](https://www.jimmybogard.com/vertical-slice-architecture/) |
| cqrs | [Microsoft CQRS](https://learn.microsoft.com/en-us/azure/architecture/patterns/cqrs) |
| cqrs-sample | [Microsoft eShopの簡略CQRS例](https://learn.microsoft.com/dotnet/architecture/microservices/microservice-ddd-cqrs-patterns/apply-simplified-microservice-cqrs-ddd-patterns) |
| es | [Microsoft Event Sourcing](https://learn.microsoft.com/en-us/azure/architecture/patterns/event-sourcing) |
| lmax | [FowlerによるLMAXの調査](https://martinfowler.com/articles/lmax.html) |
| patterns | [Richardsのアーキテクチャパターン](https://www.oreilly.com/content/software-architecture-patterns/) |
| wp | [WordPressのHooks契約](https://developer.wordpress.org/plugins/hooks/) |
| pipeline | [Apache Beamのパイプライン設計](https://beam.apache.org/documentation/pipelines/design-your-pipeline/) |
| spotify | [Spotifyのデータ処理基盤](https://engineering.atspotify.com/2024/05/data-platform-explained-part-ii) |
| saga | [AWS Sagaパターン](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/saga-patterns.html) |
| saga-sample | [AWSの旅行予約サンプル](https://github.com/aws-samples/step-functions-workflows-collection/blob/main/saga-pattern-tf/README.md) |
| mfe | [Micro Frontendsの設計](https://martinfowler.com/articles/micro-frontends.html) |
| mfe-sample | [Tractor Storeの公開サンプル](https://micro-frontends.org/tractor-store/) |
| soa-case | [Country Roadの企業内連携事例](https://aws.amazon.com/blogs/architecture/how-country-road-group-built-a-pattern-driven-integration-solution-on-aws/) |
| ignite | [Igniteの分散トランザクション](https://ignite.apache.org/docs/ignite2/latest/key-value-api/transactions) |
| ignite-case | [Apache Igniteの採用一覧](https://ignite.apache.org/use-cases/provenusecases.html) |
| hybrid-case | [GitHubのモノリス／サービス併用](https://github.blog/engineering/how-we-organize-and-get-things-done-with-serviceowners/) |
| outbox | [AWS Transactional Outbox](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html) |
| stripe-idempotency | [Stripe Idempotent requests](https://docs.stripe.com/api/idempotent_requests) |
| shopify-cursors | [Shopify Relative Cursor Pagination（2019-08-12）](https://shopify.engineering/pagination-relative-cursors) |
| shopify-graphql-pagination | [Shopify GraphQL pagination](https://shopify.dev/docs/api/usage/pagination-graphql) |
| shopify-webhook-retries | [Shopify Troubleshoot webhooks](https://shopify.dev/docs/apps/build/webhooks/troubleshoot) |
| azure-load-leveling | [Microsoft Queue-Based Load Leveling](https://learn.microsoft.com/en-us/azure/architecture/patterns/queue-based-load-leveling) |
| azure-throttling | [Microsoft Throttling Pattern](https://learn.microsoft.com/en-us/azure/architecture/patterns/throttling) |
| azure-circuit-breaker | [Microsoft Circuit Breaker Pattern](https://learn.microsoft.com/en-us/azure/architecture/patterns/circuit-breaker) |
| azure-cache-aside | [Microsoft Cache-Aside Pattern](https://learn.microsoft.com/en-us/azure/architecture/patterns/cache-aside) |
| azure-dead-letter | [Microsoft Service Bus Dead-Letter Queues](https://learn.microsoft.com/en-us/azure/service-bus-messaging/service-bus-dead-letter-queues) |
| ms-grpc-http | [Microsoft gRPC and HTTP API comparison](https://learn.microsoft.com/en-us/aspnet/core/grpc/comparison?view=aspnetcore-11.0) |
| fowler-parallel-change | [Martin Fowler, Parallel Change（2014-05-13）](https://martinfowler.com/bliki/ParallelChange.html) |

追加の実装時参照: [PostgreSQL RLS](https://www.postgresql.org/docs/current/ddl-rowsecurity.html)、[NATS JetStream consumers](https://docs.nats.io/nats-concepts/jetstream/consumers)、[Lambda Runtime Interface Emulator](https://github.com/aws/aws-lambda-runtime-interface-emulator)。これらは実装開始時に採用versionに合わせて再確認する。

今回の追加調査では、Stripeのidempotency key保持・再利用規則、ShopifyのWebhook retry回数・pagination測定値を教材の普遍的な設定値として転記しない。Stripe API v1/v2や各サービスのversionで動作が異なり、Shopifyのcursor記事は2019年の特定shopの測定だからである。採るのは「同じ操作の再送を識別する」「cursorには安定順序と走査中変更の限界がある」「失敗は上限付きで可視化する」という一般化可能な学習目的だけとする。Microsoft/AWSの資料もサービス機能の採用指示とはせず、パターンの課題と考慮点に限って利用する。確認日: 2026-12-14。

## 調査の限界

公開資料が特定の方式名を使わない場合、推測で採用例を埋めない。上表の未確認は残課題として明示するが、方式の定義や最小演習を作る妨げにはしない。後日、該当する一次資料が見つかれば台帳を更新する。古い実働アプリや書籍例を現行依存として導入しない。

追加調査: [Zalandoのmicro frontends](https://engineering.zalando.com/posts/2021/03/micro-frontends-part1.html)の本文で、本番サイトの複数チームによる独立した画面提供と統合方式の変更を確認した。

検索結果に含まれたNetflixの優先度付きload shedding記事は取得先が404となったため、今回の根拠には採用しない。load sheddingはMicrosoftのthrottling/load-leveling指針と限定的なローカル演習に基づく。

Mermaidはテキストの静的確認までで、実レンダラーでの表示検証は今回未実施。新規参照先の全件HTTP健全性検査も行っていない。料金は料金ページだけでなく東京リージョンPrice Listを取得し、[AWS.md](AWS.md)にSKU・publicationDate・算術を記録した。
