"""標準libraryだけで学習資料とTerraformの構造境界を検査する.

Terraformのparserやprovider schema validatorではなく、構造上の契約を確認する。
Terraform実行、shell command、download、AWS requestは行わない。
"""

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
TF = ROOT / "infra/terraform"

REQUIRED_CAPABILITY_LABELS = [
    "aggregation/bulk processing",
    "import/export",
    "soft delete/restore",
    "data versioning",
    "authentication/authorization",
    "rbac",
    "abac",
    "pool/bridge/silo/cell",
    "tenant isolation",
    "rate limiting",
    "audit log",
    "command / query",
    "state machine",
    "approval",
    "transactions",
    "optimistic locking",
    "pessimistic locking",
    "idempotency",
    "mutual exclusion",
    "eventual consistency",
    "saga/compensation",
    "transactional outbox",
    "synchronous/asynchronous",
    "rest/grpc",
    "pub/sub",
    "message queue",
    "background job",
    "scheduled task",
    "websocket",
    "sse",
    "local webhook",
    "retry/exponential backoff",
    "timeout/circuit breaker",
    "dead letter queue",
    "cache/cache invalidation",
    "connection pooling",
    "database indexes",
    "load balancing",
    "horizontal scaling",
    "feature flags",
    "plugin mechanism",
    "failure isolation",
]


def require(condition, message):
    """条件が偽なら契約違反としてValueErrorを送出する."""
    if not condition:
        raise ValueError(message)


def tokens(text):
    """commentとquoted stringを無視してHCL delimiterを順に返す."""
    pattern = r'"(?:\\.|[^"\\])*"|//[^\n]*|\#[^\n]*|/\*.*?\*/|[{}\[\]()]'
    for match in re.finditer(pattern, text, re.S):
        token = match.group()
        if token in "{}[]()":
            yield token, match.start()


def balanced(text):
    """HCL風textの括弧が正しく対応していることを確認する."""
    stack = []
    matching = {"}": "{", "]": "[", ")": "("}
    for token, _ in tokens(text):
        if token in "{[(":
            stack.append(token)
        else:
            require(
                bool(stack) and stack.pop() == matching[token],
                "Unbalanced HCL delimiters",
            )
    require(not stack, "Unclosed HCL delimiter")


def resource_blocks(text, resource_type):
    """指定resource typeのbalanced blockをsource順に抽出する."""
    blocks = []
    pattern = rf'resource\s+"{re.escape(resource_type)}"\s+"[^"]+"\s*\{{'
    for match in re.finditer(pattern, text):
        start = match.end() - 1
        depth = 0
        for token, pos in tokens(text[start:]):
            if token == "{":
                depth += 1
            elif token == "}":
                depth -= 1
                if depth == 0:
                    blocks.append(text[start : start + pos + 1])
                    break
    return blocks


def has_assignment(text, name, value):
    """nameに指定値が割り当てられているかを境界付きで判定する."""
    return bool(
        re.search(rf"\b{re.escape(name)}\s*=\s*{re.escape(value)}(?:\s|$)", text)
    )


def check_host_security(text):
    """Host moduleのnetwork、metadata、disk、bootstrap制約を検査する."""
    balanced(text)
    ingress = resource_blocks(text, "aws_vpc_security_group_ingress_rule")
    require(len(ingress) == 1, "Use one explicit SG-based ingress edge definition")
    require(
        "referenced_security_group_id" in ingress[0],
        "Ingress must reference a source SG",
    )
    require(
        not re.search(r"\bcidr_ipv[46]\s*=", ingress[0]),
        "Public/CIDR ingress is outside this lab contract",
    )
    require(has_assignment(text, "http_tokens", '"required"'), "IMDSv2 is required")
    require(
        has_assignment(text, "http_put_response_hop_limit", "1"),
        "Containers must not inherit the host metadata path",
    )
    require(
        has_assignment(text, "cpu_credits", '"standard"'),
        "Unlimited CPU credits are outside the cost contract",
    )
    disk_blocks = resource_blocks(text, "aws_ebs_volume") + resource_blocks(
        text, "aws_instance"
    )
    require(len(disk_blocks) == 2, "Expected owned data disks and instance root disks")
    for block in disk_blocks:
        require(
            has_assignment(block, "encrypted", "true"), "All disks must be encrypted"
        )
    require(
        "user_data" not in text and "provisioner" not in text,
        "Runtime/bootstrap execution is out of scope",
    )


def check_image_security(text):
    """Image moduleの公開範囲、資源上限、data保護設定を検査する."""
    balanced(text)
    bucket = resource_blocks(text, "aws_s3_bucket")
    require(
        len(bucket) == 1 and has_assignment(bucket[0], "force_destroy", "false"),
        "Bucket removal requires explicit emptying",
    )
    for flag in [
        "block_public_acls",
        "block_public_policy",
        "ignore_public_acls",
        "restrict_public_buckets",
    ]:
        require(has_assignment(text, flag, "true"), f"{flag} must stay enabled")
    for field, value in [
        ("memory_size", "512"),
        ("timeout", "10"),
        ("reserved_concurrent_executions", "1"),
        ("retention_in_days", "1"),
    ]:
        require(
            has_assignment(text, field, value),
            f"Bounded image setting missing: {field}",
        )
    require(
        "aws_lambda_function_url" not in text, "No public function endpoint is planned"
    )


def check_curriculum_coverage(capabilities_text=None, plan_texts=None):
    """共通capability・tenant演習と03以降のlogin参照の欠落を検査する."""
    capabilities_path = DOCS / "CAPABILITIES.md"
    if capabilities_text is None:
        capabilities_text = capabilities_path.read_text()

    project_rows = re.findall(r"^\| (\d{2}) [^|]+\|", capabilities_text, re.M)
    require(
        project_rows == [f"{number:02}" for number in range(1, 26)],
        "Capability matrix must contain the 25 project rows in order",
    )
    lowered_capabilities = capabilities_text.casefold()
    for label in REQUIRED_CAPABILITY_LABELS:
        require(
            label.casefold() in lowered_capabilities,
            f"Capability matrix missing requested pattern: {label}",
        )

    plans = {
        plan.name: plan.read_text()
        for plan in sorted((DOCS / "architectures").glob("*.md"))
    }
    if plan_texts:
        plans.update(plan_texts)
    require(len(plans) == 25, "Expected 25 individual curriculum plans")

    for name, text in plans.items():
        section_four = re.search(r"^## 4\..*?(?=^## 5\.)", text, re.M | re.S)
        section_eight = re.search(r"^## 8\..*?(?=^## 9\.)", text, re.M | re.S)
        require(section_four is not None, f"{name}: missing minimum feature section")
        require(section_eight is not None, f"{name}: missing exercise section")
        feature_text = section_four.group().casefold()
        exercise_text = section_eight.group()
        require(
            "../common.md" in feature_text and "../capabilities.md" in feature_text,
            f"{name}: minimum requirements must refer to shared contracts",
        )
        if int(name[:2]) >= 3:
            require(
                "../common.md#03以降のローカルログイン" in feature_text,
                f"{name}: missing local login contract",
            )
        require(
            "tenant" in feature_text or "テナント" in feature_text,
            f"{name}: primary resource is not explicitly tenant-aware",
        )
        require(
            "G01〜G06" in exercise_text,
            f"{name}: missing the shared tenant-boundary exercise",
        )
        require(
            "正常系・失敗系" in exercise_text,
            f"{name}: missing normal and failure exercises",
        )

    first_plan = plans["01-monolith.md"]
    first_features = re.search(r"^## 4\..*?(?=^## 5\.)", first_plan, re.M | re.S)
    require(
        first_features is not None and "現行01にはない" in first_features.group(),
        "01 must disclose that tenant support is not yet implemented",
    )

    service_plan = plans["10-microservices.md"]
    require(
        "shipment replica 1" in service_plan.casefold()
        and "shipment replica 2" in service_plan.casefold()
        and "bounded load balancer" in service_plan.casefold()
        and "両方停止時" in service_plan,
        "10: load-balancing replicas and failure behavior must agree",
    )

    serverless_plan = plans["12-serverless.md"]
    serverless_features = re.search(
        r"^## 4\..*?(?=^## 5\.)", serverless_plan, re.M | re.S
    )
    require(
        serverless_features is not None
        and "quota" in serverless_features.group().casefold()
        and "cache" in serverless_features.group().casefold()
        and "無効化" in serverless_features.group(),
        "12: tenant rate limit and cache invalidation must be specified",
    )

    onion_plan = plans["15-onion.md"]
    require(
        ".data/" in onion_plan
        and "生成quote snapshots" in onion_plan
        and "料金表fixtureは保持" in onion_plan,
        "15: generated quote persistence and cleanup must agree",
    )

    event_sourcing_plan = plans["18-event-sourcing.md"]
    require(
        "訂正eventをupdate相当" in event_sourcing_plan
        and "閉鎖eventをdelete相当" in event_sourcing_plan
        and ".data/events.db" in event_sourcing_plan,
        "18: event-sourcing equivalents and durable source of truth are required",
    )

    pipeline_plan = plans["20-pipeline.md"]
    require(
        ".data/" in pipeline_plan
        and "run record" in pipeline_plan.casefold()
        and "入力fixtureは保持" in pipeline_plan,
        "20: run persistence and generated-data cleanup must agree",
    )

    frontend_plan = plans["22-micro-frontends.md"]
    require(
        "tenant A/B" in frontend_plan and "合成1社" not in frontend_plan,
        "22: plan must retain the portfolio-wide two-tenant requirement",
    )


def check_documents():
    """計画書の必須構造、diagram、link、markdown整形を検査する."""
    plans = sorted((DOCS / "architectures").glob("*.md"))
    require(len(plans) == 25, "Expected all 25 architecture plans")
    expected = {
        "PLAN.md",
        "COMPARISON.md",
        "COMMON.md",
        "TENANCY.md",
        "CAPABILITIES.md",
        "AWS.md",
        "PORTABILITY.md",
        "SOURCES.md",
        "VALIDATION.md",
    }
    require(
        all((DOCS / name).is_file() for name in expected),
        "Missing common plan document",
    )
    for plan in plans:
        text = plan.read_text()
        numbers = re.findall(r"^## (\d+)\.", text, re.M)
        require(
            numbers == [str(i) for i in range(1, 12)],
            f"{plan.name}: expected sections 1-11",
        )
        require(
            text.count("```mermaid") == 3,
            f"{plan.name}: expected software/AWS/sequence diagrams",
        )
        require(
            "sequenceDiagram" in text and "呼" in text and "依存" in text,
            f"{plan.name}: missing code pathway",
        )
        require(
            f"labs/{plan.stem}/main.tf" in text,
            f"{plan.name}: missing Terraform mapping",
        )
        for index in ["PLAN.md", "COMPARISON.md"]:
            require(
                plan.name in (DOCS / index).read_text(), f"{index}: missing {plan.name}"
            )
    markdown = list(DOCS.rglob("*.md")) + [TF / "README.md", ROOT / "README.md"]
    for path in markdown:
        text = path.read_text()
        require(text.endswith("\n"), f"{path}: missing newline")
        require(not re.search(r"[ \t]+$", text, re.M), f"{path}: trailing whitespace")
        require(
            len(re.findall(r"^```", text, re.M)) % 2 == 0,
            f"{path}: unclosed code fence",
        )
        require(not re.search(r"\b(?:TODO|TBD)\b", text), f"{path}: unfilled marker")
        for target in re.findall(r"!?\[[^\]\n]*\]\(([^)\n]+)\)", text):
            if target.startswith(("https://", "http://", "#")):
                continue
            local = target.split("#")[0]
            require(
                (path.parent / local).exists(), f"{path}: broken local link {target}"
            )
    return len(markdown), len(plans)


def check_topologies():
    """Topology JSON、Terraform host/edge、AWS diagramの一致を確認する."""
    topologies = json.loads((DOCS / "aws-topology.json").read_text())
    require(len(topologies) == 24, "Expected 24 host topologies plus the Lambda root")
    for topology in topologies:
        slug = topology["slug"]
        names = set(topology["nodes"])
        root = TF / "labs" / slug
        local = (root / "locals.tf").read_text()
        diagram = (DOCS / "architectures" / f"{slug}.md").read_text()
        node_section = re.split(r"\bnodes\s*=\s*\{", local, maxsplit=1)[1]
        node_section = re.split(r"\bconnections\s*=\s*\{", node_section, maxsplit=1)[0]
        actual_nodes = dict(
            re.findall(
                r'"([a-z0-9-]+)"\s*=\s*\{\s*data_disk\s*=\s*(true|false)\s*\}',
                node_section,
            )
        )
        require(set(actual_nodes) == names, f"{slug}: node ownership mismatch")
        for name, config in topology["nodes"].items():
            require(
                actual_nodes[name] == str(config["data"]).lower(),
                f"{slug}: disk ownership mismatch",
            )
            require(f"EC2: {name}" in diagram, f"{slug}: missing host in AWS diagram")
        actual_edges = re.findall(
            r'\{\s*source\s*=\s*"([a-z0-9-]+)",\s*target\s*=\s*"([a-z0-9-]+)",\s*port\s*=\s*(\d+)\s*\}',
            local,
        )
        expected_edges = {
            (edge["source"], edge["target"], edge["port"]) for edge in topology["edges"]
        }
        require(
            {(a, b, int(p)) for a, b, p in actual_edges} == expected_edges,
            f"{slug}: connection contract mismatch",
        )
        for source, target, port in expected_edges:
            require(
                source in names
                and target in names
                and source != target
                and 1 <= port <= 65535,
                f"{slug}: invalid network edge",
            )
            arrow = (
                f"{source.replace('-', '_')} -->|TCP {port}| {target.replace('-', '_')}"
            )
            require(arrow in diagram, f"{slug}: diagram/SG mismatch")
        require(
            '"../../modules/lab-hosts"' in (root / "main.tf").read_text(),
            f"{slug}: incorrect module",
        )
        if slug in ["07-tenant-silo", "11-cell-based"]:
            entry = "edge" if slug.startswith("07") else "router"
            require(
                all(a == entry and port == 8080 for a, b, port in expected_edges),
                f"{slug}: tenant/cell lateral communication is forbidden",
            )
            owners = [
                name for name, config in topology["nodes"].items() if config["data"]
            ]
            if slug.startswith("07"):
                require(
                    set(owners) == {"tenant-a", "tenant-b"},
                    "Silo needs exclusive tenant disks",
                )
            else:
                require(
                    {"cell-a", "cell-b"}.issubset(owners), "Cells need exclusive disks"
                )
    require(
        len(list((TF / "labs").iterdir())) == 25,
        "Expected independent roots for all 25 labs",
    )
    return len(topologies)


def check_terraform_structure():
    """Terraform module構成とresource ownershipの静的契約を検査する."""
    files = (
        list(TF.rglob("*.tf")) + list(TF.rglob("*.tftest.hcl")) + [TF / ".tflint.hcl"]
    )
    for path in files:
        text = path.read_text()
        balanced(text)
        require(not re.search(r"[ \t]+$", text, re.M), f"{path}: trailing whitespace")
        require(
            not re.search(r'\bprovisioner\s+"', text),
            f"{path}: executable provisioning is out of scope",
        )
        if path.name.endswith(".tftest.hcl"):
            require('mock_provider "aws"' in text, f"{path}: no live AWS test")
            require(
                all(x == "plan" for x in re.findall(r"command\s*=\s*(\w+)", text)),
                f"{path}: tests must not apply",
            )
    for path in (TF / "labs").iterdir():
        provider = (path / "providers.tf").read_text()
        require(
            "allowed_account_ids" in provider and '"ap-northeast-1"' in provider,
            f"{path}: provider target not bounded",
        )
        require(
            "skip_credentials_validation" not in provider,
            f"{path}: do not bypass credential validation",
        )
    check_host_security((TF / "modules/lab-hosts/main.tf").read_text())
    check_image_security((TF / "modules/image-function/main.tf").read_text())
    return len(files)


def check_estimate():
    """AWS見積りの前提と生成値が計画上の制約を満たすか確認する."""
    text = (DOCS / "PLAN.md").read_text()
    times = [(int(a), int(b)) for a, b in re.findall(r"\| (\d+)〜(\d+)h \|", text)]
    require(len(times) == 25, "Expected one effort estimate per lab")
    require(
        sum(a for a, b in times) == 125 and sum(b for a, b in times) == 197,
        "Effort total mismatch",
    )
    cost = (
        1000 * 0.5 * 0.0000133334
        + 1000 * 0.0000002
        + 0.1 * 0.025 / 30
        + 2 * 0.0047
        + 0.00037
        + 0.01 * 0.76
        + 0.01 * 0.033 / 30
        + 0.1 * 0.114
    )
    require(round(cost, 3) == 0.036, "Lambda example cost mismatch")


def main():
    """計画・Terraformの全検査を実行し、結果と終了statusを返す."""
    check_curriculum_coverage()
    documents, plans = check_documents()
    topologies = check_topologies()
    hcl_files = check_terraform_structure()
    check_estimate()
    print(
        f"PASS: {documents} Markdown documents, {plans} plans, {topologies} host topologies + 1 Lambda root, {hcl_files} HCL files"
    )
    print(
        "Structural checks only: Terraform fmt/validate/test/tflint and Mermaid rendering remain unverified."
    )


if __name__ == "__main__":
    main()
