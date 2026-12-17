"""HRのpassword認証と、両serviceが共有DBで検証するopaque sessionを担当する.

認証結果を任意headerやclient指定tenantへ置かず、membershipからActorを作る。
KDF/試行制限はこのprocess内、sessionの回転/期限/削除は共有DBの保証として分ける。
"""

import hashlib
import secrets
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from threading import BoundedSemaphore, Lock
from typing import Literal

from pydantic import BaseModel, ConfigDict

from workforce.common.contracts import Actor, Rejected
from workforce.common.db import Database, Row
from workforce.common.passwords import hash_password, verify_password


def utc_now() -> datetime:
    """本番の絶対期限にUTCを使い、試験ではclockとして差し替えられるようにする."""
    return datetime.now(UTC)


def token_hash(token: str) -> str:
    """lookup前にcookieの長さを有限にし、生のIDをDBへ残さない."""
    if not 1 <= len(token) <= 128:
        raise Rejected(401)
    return hashlib.sha256(token.encode()).hexdigest()


class Membership(BaseModel):
    """DB由来のtenant/roleも固定集合へ検証し、不明な所属を拒否する."""

    model_config = ConfigDict(strict=True)
    tenant_id: Literal["A", "B"]
    role: Literal["editor", "viewer"]
    username: str


@dataclass(frozen=True, repr=False)
class Session:
    """HTTPがCookie/hidden fieldへ渡す値。logやreprへ出力しない."""

    token: str
    csrf: str


class Identity:
    """sessionはDB、KDF/試行枠はprocess内に上限を設ける."""

    def __init__(
        self, database: Database, *, clock: Callable[[], datetime] = utc_now
    ) -> None:
        """clockを注入し、未知利用者にも同じcostのdummy照合を準備する."""
        self.db = database
        self.clock = clock
        self._dummy = hash_password(secrets.token_urlsafe(32))
        self._kdf = BoundedSemaphore(2)
        self._lock = Lock()
        self._attempts: dict[str, list[float]] = {}

    def set_password(self, username: str, password: str) -> None:
        """対話初期化だけから使い、既存合成利用者のPHCを更新する."""
        encoded = hash_password(password)
        with self.db.connection() as conn:
            result = conn.execute(
                "UPDATE users SET password_hash = %s WHERE username = %s",
                (encoded, username),
            )
            if result.rowcount != 1:
                raise Rejected(404)
            conn.execute("DELETE FROM sessions WHERE username = %s", (username,))

    def create_session(self) -> Session:
        """期限切れを掃除し、未認証5分/総数256のDB sessionを作る."""
        session = Session(secrets.token_urlsafe(32), secrets.token_urlsafe(32))
        now = self.clock()
        with self.db.connection() as conn:
            conn.execute("SELECT pg_advisory_xact_lock(404, 256)")
            conn.execute("DELETE FROM sessions WHERE expires_at <= %s", (now,))
            count = conn.execute("SELECT count(*) AS n FROM sessions").fetchone()
            if count is None or count["n"] >= 256:
                raise Rejected(429)
            conn.execute(
                "INSERT INTO sessions (id_hash, csrf, expires_at) VALUES (%s, %s, %s)",
                (token_hash(session.token), session.csrf, now + timedelta(minutes=5)),
            )
        return session

    def lookup(self, token: str) -> Row:
        """期限前のsessionだけを返す。存在や内部値をエラーへ含めない."""
        with self.db.connection() as conn:
            row = conn.execute(
                "SELECT csrf, username, expires_at FROM sessions "
                "WHERE id_hash = %s AND expires_at > %s",
                (token_hash(token), self.clock()),
            ).fetchone()
        if row is None:
            raise Rejected(401)
        return row

    def actor(self, token: str) -> Actor:
        """sessionとmembershipを毎回DBで照合し、logoutを両serviceへ反映する."""
        with self.db.connection() as conn:
            row = conn.execute(
                "SELECT m.username, m.tenant_id, m.role FROM sessions AS s "
                "JOIN memberships AS m ON m.username = s.username "
                "WHERE s.id_hash = %s AND s.expires_at > %s",
                (token_hash(token), self.clock()),
            ).fetchone()
        if row is None:
            raise Rejected(401)
        membership = Membership.model_validate(row)
        return Actor(membership.tenant_id, membership.username, membership.role)

    def check_csrf(self, token: str, csrf: str) -> None:
        """定数時間比較でsessionに結び付いたCSRFを検証する."""
        row = self.lookup(token)
        if (
            not csrf.isascii()
            or len(csrf) > 128
            or not secrets.compare_digest(row["csrf"], csrf)
        ):
            raise Rejected(403)

    def _admit(self, username: str, ip: str) -> None:
        """ローカルproxy経由の粗い試行枠を、個人識別や分散rate制御と混同しない."""
        now = self.clock().timestamp()
        with self._lock:
            self._attempts = {
                key: [value for value in attempts if value > now - 60]
                for key, attempts in self._attempts.items()
                if attempts and attempts[-1] > now - 60
            }
            if len(self._attempts) >= 512:
                raise Rejected(429)
            for key, maximum in (("user:" + username, 5), ("ip:" + ip, 10)):
                attempts = self._attempts.setdefault(key, [])
                if len(attempts) >= maximum:
                    raise Rejected(429)
            self._attempts["user:" + username].append(now)
            self._attempts["ip:" + ip].append(now)

    def login(
        self, token: str, csrf: str, username: str, password: str, ip: str
    ) -> Session:
        """CSRF/試行枠の後に実KDFを行い、旧IDを再照合してから回転する."""
        self.check_csrf(token, csrf)
        if len(username) > 40:
            raise Rejected(400)
        self._admit(username, ip)
        if not self._kdf.acquire(blocking=False):
            raise Rejected(429)
        try:
            with self.db.connection() as conn:
                row = conn.execute(
                    "SELECT password_hash FROM users WHERE username = %s", (username,)
                ).fetchone()
            encoded = (
                row["password_hash"] if row and row["password_hash"] else self._dummy
            )
            valid = verify_password(password, encoded)
        finally:
            self._kdf.release()
        if not valid or row is None or row["password_hash"] is None:
            raise Rejected(401)
        session = Session(secrets.token_urlsafe(32), secrets.token_urlsafe(32))
        with self.db.connection() as conn:
            old = conn.execute(
                "DELETE FROM sessions WHERE id_hash = %s AND csrf = %s "
                "AND expires_at > %s RETURNING id_hash",
                (token_hash(token), csrf, self.clock()),
            ).fetchone()
            if old is None:
                raise Rejected(401)
            conn.execute(
                "INSERT INTO sessions (id_hash, csrf, username, expires_at) "
                "VALUES (%s, %s, %s, %s)",
                (
                    token_hash(session.token),
                    session.csrf,
                    username,
                    self.clock() + timedelta(minutes=30),
                ),
            )
        return session

    def logout(self, token: str, csrf: str) -> None:
        """CSRFを照合後、共有sessionを削除して全serviceで再利用できなくする."""
        self.check_csrf(token, csrf)
        with self.db.connection() as conn:
            conn.execute(
                "DELETE FROM sessions WHERE id_hash = %s", (token_hash(token),)
            )
