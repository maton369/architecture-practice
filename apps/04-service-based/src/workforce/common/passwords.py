"""Argon2idを既存実装へ委譲し、生成/照合に同じcostと入力上限を適用する.

DBへ保存するのはsalt/計算条件込みのPHC文字列。既定costの将来変更や不正な
保存値による巨大memory割当てを避けるため、照合前に条件を固定値と比較する。
"""

from argon2 import PasswordHasher, extract_parameters
from argon2.exceptions import InvalidHashError, VerifyMismatchError
from argon2.low_level import Type

HASHER = PasswordHasher(
    time_cost=2,
    memory_cost=19456,
    parallelism=1,
    hash_len=32,
    salt_len=16,
    type=Type.ID,
)


def validate_password(password: str, *, setting: bool = False) -> None:
    """切捨て・trimをせず、設定時の下限と共通のUTF8/文字/byte上限を検証する."""
    try:
        size = len(password.encode("utf-8"))
    except UnicodeEncodeError as exc:
        raise ValueError("Invalid password input") from exc
    minimum = 8 if setting else 1
    if not minimum <= len(password) <= 128 or size > 512:
        raise ValueError("Invalid password input")


def hash_password(password: str) -> str:
    """設定時の入力を検証し、CSPRNGによる新しいsalt付きのPHCを返す."""
    validate_password(password, setting=True)
    return HASHER.hash(password)


def verify_password(password: str, encoded: str) -> bool:
    """保存PHCのcostを検査し、通常の誤入力だけをFalseとして返す."""
    validate_password(password)
    if len(encoded) > 128:
        raise ValueError("Invalid saved password hash")
    try:
        parameters = extract_parameters(encoded)
    except InvalidHashError as exc:
        raise ValueError("Invalid saved password hash") from exc
    if (
        parameters.type is not Type.ID
        or parameters.version != 19
        or parameters.memory_cost != 19456
        or parameters.time_cost != 2
        or parameters.parallelism != 1
        or parameters.hash_len != 32
        or parameters.salt_len != 16
    ):
        raise ValueError("Invalid saved password hash")
    try:
        return HASHER.verify(encoded, password)
    except VerifyMismatchError:
        return False
