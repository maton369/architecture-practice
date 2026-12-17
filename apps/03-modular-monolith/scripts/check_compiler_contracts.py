"""実コンパイラーでprivate importとScope寿命の拒否を確認する。fixtureだけは生成コードとする."""

import json
import subprocess
import tempfile
from pathlib import Path

APP = Path(__file__).resolve().parents[1]


def compiler(source, directory):
    """実buildのrlibを使い、fixtureを外部crateとしてコンパイルする."""
    path = directory / "contract.rs"
    path.write_text(source)
    records = [
        json.loads(line)
        for line in (APP / ".build/reports/artifacts.jsonl").read_text().splitlines()
    ]
    artifacts = {
        record["target"]["name"]: Path(filename)
        for record in records
        if record.get("reason") == "compiler-artifact"
        for filename in record.get("filenames", [])
        if filename.endswith(".rlib")
    }
    args = [
        "rustc",
        "--edition=2024",
        "--crate-type=lib",
        str(path),
        "--out-dir",
        str(directory),
    ]
    for parent in sorted(
        {
            str(Path(filename).parent)
            for record in records
            for filename in record.get("filenames", [])
        }
    ):
        args.extend(["-L", f"dependency={parent}"])
    for name in [
        "lab_core",
        "lab_db",
        "lab_identity",
        "lab_catalog",
        "lab_inventory",
        "lab_orders",
        "rusqlite",
    ]:
        if name not in artifacts:
            raise ValueError(
                "Run cargo build --workspace --message-format=json before compiler contracts"
            )
        args.extend(["--extern", f"{name}={artifacts[name]}"])
    return subprocess.run(args, capture_output=True, text=True, check=False)


def main():
    """正例の成功が前提で、負例が狙った理由で失敗した場合だけ合格にする."""
    uow = APP / "crates/application/src/uow.rs"
    prefix = f'#[path = "{uow}"] mod uow;\n'
    positive = (
        prefix
        + "pub fn read(db:&lab_db::Database,actor:&lab_identity::Actor)->Result<lab_catalog::Product,lab_core::Error> {uow::within(db,actor,uow::Mode::Read,|scope|scope.catalog.get(1))}"
    )
    lifetime = (
        prefix
        + "pub fn leak<'a>(db:&lab_db::Database,actor:&'a lab_identity::Actor)->Result<lab_catalog::Api<'a>,lab_core::Error> {uow::within(db,actor,uow::Mode::Read,|scope|Ok(scope.catalog))}"
    )
    private = "use lab_catalog::store;"
    with tempfile.TemporaryDirectory() as temporary:
        directory = Path(temporary)
        if compiler(positive, directory).returncode != 0:
            raise ValueError("Positive Scope fixture did not compile")
        for source, expected in [
            (lifetime, "lifetime may not live long enough"),
            (private, "is private"),
        ]:
            result = compiler(source, directory)
            if result.returncode == 0 or expected not in result.stderr:
                raise ValueError(
                    "Compiler did not reject the intended boundary violation"
                )
    print(
        "Compiler contracts: public API succeeds; private import and escaped Scope fail"
    )


if __name__ == "__main__":
    main()
