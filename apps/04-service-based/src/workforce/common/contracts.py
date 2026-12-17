"""HTTPへ公開できる失敗と、認証から確立する主体・入力の契約を定義する."""

import unicodedata
from dataclasses import dataclass
from typing import Literal


class Rejected(Exception):
    """driverの詳細を外へ返さず、固定の業務statusだけを運ぶ."""

    def __init__(self, status: int) -> None:
        """公開するstatusを限定し、入力やSQLをmessageへ入れない."""
        super().__init__(str(status))
        self.status = status


@dataclass(frozen=True)
class Actor:
    """sessionのmembershipから作る主体。formのtenant/roleから生成しない."""

    tenant: Literal["A", "B"]
    username: str
    role: Literal["editor", "viewer"]

    def require_write(self) -> None:
        """HTTPだけでなく業務入口でもviewerの更新を拒否する."""
        if self.role != "editor":
            raise Rejected(403)


def label(value: str, maximum: int) -> str:
    """検索/表示に制御文字を持ち込まず、trim後のUnicode長を制限する."""
    value = value.strip()
    if not value or len(value) > maximum:
        raise Rejected(400)
    if any(unicodedata.category(character).startswith("C") for character in value):
        raise Rejected(400)
    return value
