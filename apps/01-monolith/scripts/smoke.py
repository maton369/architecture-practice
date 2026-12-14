"""browserや外部networkを使わず、実HTTP formの主要導線を検証する。"""

import http.cookiejar
import re
import urllib.error
import urllib.parse
import urllib.request

BASE = "http://127.0.0.1:18001"


class Browser:
    """cookieとCSRF tokenを保持してlocal HTTP requestを送るclient。"""

    def __init__(self):
        """cookie jar付きのHTTP openerを作成する。"""
        self.opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())
        )
        self.csrf = ""

    def request(self, path="/", form=None):
        """local serverへrequestを送り、応答と遷移先を返す。

        Args:
            path: requestするpath。
            form: POSTするform値。省略時はGET requestになる。

        Returns:
            HTTP status、HTML本文、応答URLのpath。
        """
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
        """指定した合成会員をsessionへ選択する。

        Args:
            member: fixtureに定義された会員名。

        Raises:
            SystemExit: 会員選択requestが成功しない場合。
        """
        self.request()
        status, _, _ = self.request("/session", {"csrf": self.csrf, "member": member})
        if status != 200:
            raise SystemExit(f"Fixture selection failed: {status}")


def require(condition, message):
    """条件が偽なら理由を示してsmoke checkを停止する。

    Args:
        condition: 成立している必要がある条件。
        message: 条件に違反したときのエラー内容。

    Raises:
        SystemExit: 条件が偽の場合。
    """
    if not condition:
        raise SystemExit(message)


def check_book_crud(alice, bob):
    """書籍CRUDと閲覧のみ会員の更新拒否をHTTP経由で確かめる。

    Args:
        alice: 書籍作成・削除を行う会員client。
        bob: 書籍更新を行う会員client。
    """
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
    """貸出、返却、所有者分離、書籍CRUDのsmoke checkを実行する。"""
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
