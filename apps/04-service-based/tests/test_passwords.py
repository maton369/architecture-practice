"""実Argon2idでsalt・保存形式・入力境界・不正な保存値を検査する."""

import pytest

from workforce.common.passwords import hash_password, verify_password


def test_hashes_with_unique_salt() -> None:
    """同じ入力でも別hashとなり、空白を除去せず正誤を照合する."""
    first = hash_password(" 合成password ")
    second = hash_password(" 合成password ")
    assert first != second
    assert first.startswith("$argon2id$v=19$m=19456,t=2,p=1$")
    assert verify_password(" 合成password ", first)
    assert not verify_password("合成password", first)


@pytest.mark.parametrize("password", ["", "短い", "a" * 129, "🦉" * 129, "\ud800" * 8])
def test_rejects_invalid_input(password: str) -> None:
    """文字/byte上限とUTF8妥当性を、KDFの実行前に検証する."""
    with pytest.raises(ValueError):
        hash_password(password)


def test_accepts_unicode_boundary_and_rejects_saved_cost() -> None:
    """最大512byteを受け付け、不正なPHC/過大costをKDF前に拒否する."""
    encoded = hash_password("🦉" * 128)
    assert verify_password("🦉" * 128, encoded)
    assert not verify_password("短い", encoded)
    for damaged in ("not-a-hash", encoded.replace("m=19456", "m=99999999")):
        with pytest.raises(ValueError):
            verify_password("🦉" * 128, damaged)
