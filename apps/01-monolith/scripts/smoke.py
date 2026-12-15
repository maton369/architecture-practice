"""稼働中の図書館へ localhost の実 HTTP form を送り、主要導線を確認する.

make smoke から呼ばれ、Cookie と画面の CSRF token を引き継いで蔵書 CRUD・貸出・返却を行う。
合成 DB に操作結果を残すため、停止中の静的検査や一時 DB の単体試験とは実行範囲が異なる。
browser の実描画は確認せず、外部サービスや実利用者の情報も使わない。
"""

import http.cookiejar
import re
import urllib.error
import urllib.parse
import urllib.request

# loopback 上の実 HTTP form を操作し、browser automation や外部通信なしで主要導線を確認する。
BASE = "http://127.0.0.1:18001"


class Browser:
    """cookieとCSRF tokenを保持してHTTP formを送る教材用client."""

    def __init__(self):
        """Cookie jarを初期化し、未取得のCSRF tokenを空にする."""
        self.opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())
        )
        self.csrf = ""

    def request(self, path="/", form=None):
        """Loopback serverへ要求し、status・HTML・最終pathを返す."""
        body = None if form is None else urllib.parse.urlencode(form).encode()
        request = urllib.request.Request(BASE + path, data=body)
        try:
            response = self.opener.open(request, timeout=8)
        except urllib.error.HTTPError as error:
            response = error
        with response:
            html = response.read().decode()
            match = re.search(r'name="csrf"\s+value="([^"]+)"', html)
            if match:
                self.csrf = match[1]
            return response.status, html, urllib.parse.urlsplit(response.url).path

    def choose(self, member):
        """CSRF保護を通して合成利用者を選択する."""
        self.request()
        status, _, _ = self.request("/session", {"csrf": self.csrf, "member": member})
        if status != 200:
            raise SystemExit(f"Fixture selection failed: {status}")


def require(condition, message):
    """条件が偽ならsmoke testを理由付きで失敗させる."""
    if not condition:
        raise SystemExit(message)


def check_book_crud(alice, bob):
    """蔵書CRUDとread-only利用者による更新拒否をHTTP経由で確認する."""
    status, html, path = alice.request(
        "/books",
        {"csrf": alice.csrf, "title": "CRUD確認用の架空本", "author": "架空 著者"},
    )
    require(status == 200 and path.startswith("/books/"), "Create book failed")
    require("CRUD確認用の架空本" in html, "Created book not readable")
    viewer = Browser()
    viewer.choose("viewer")
    status, _, _ = viewer.request(
        path, {"csrf": viewer.csrf, "title": "変更不可", "author": "著者"}
    )
    require(status == 403, "Viewer could update catalogue")
    status, html, _ = bob.request(
        path,
        {"csrf": bob.csrf, "title": "CRUD編集後の架空本", "author": "別の架空著者"},
    )
    require(status == 200 and "CRUD編集後の架空本" in html, "Update book failed")
    status, _, _ = alice.request(
        path + "/delete", {"csrf": alice.csrf, "confirm": "yes"}
    )
    require(status == 200, "Delete book failed")
    status, _, _ = alice.request(path)
    require(status == 404, "Deleted book remains readable")


def main():
    """貸出・返却・権限拒否・CRUD・healthの主要HTTP導線を検証する."""
    alice, bob = Browser(), Browser()
    alice.choose("alice")
    bob.choose("bob")
    status, html, loan_path = alice.request(
        "/books/1/borrow", {"csrf": alice.csrf, "member_id": "bob"}
    )
    require(
        status == 200 and loan_path.startswith("/loans/"),
        "Borrow failed; start with book 1 available",
    )
    require("貸出中" in html, "Borrowed state not visible")
    for path, form in [(loan_path, None), (loan_path + "/return", {"csrf": bob.csrf})]:
        status, html, _ = bob.request(path, form)
        require(
            status == 404 and "小さな図書館の設計" not in html, "Owner isolation failed"
        )
    status, _, _ = alice.request("/books/1/borrow", {"csrf": alice.csrf})
    require(status == 409, "Duplicate borrow was accepted")
    status, _, _ = alice.request(loan_path + "/return", {"csrf": "invalid"})
    require(status == 403, "Invalid CSRF was accepted")
    status, html, _ = alice.request(loan_path + "/return", {"csrf": alice.csrf})
    require(status == 200 and "返却済み" in html, "Return failed")
    status, html, _ = alice.request(loan_path + "/return", {"csrf": alice.csrf})
    require(status == 200 and "返却済み" in html, "Return replay failed")
    status, _, _ = alice.request(
        "/books/1/delete", {"csrf": alice.csrf, "confirm": "yes"}
    )
    require(status == 409, "Book with returned loan history was deleted")
    check_book_crud(alice, bob)
    with urllib.request.urlopen(BASE + "/healthz", timeout=4) as response:
        require(response.status == 204, "Healthcheck failed")
    print(
        "PASS: real HTTP book CRUD, read-only rejection, loan history protection, borrow/return, owner isolation, duplicate/CSRF rejection and health"
    )


if __name__ == "__main__":
    main()
