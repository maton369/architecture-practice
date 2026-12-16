import { html } from "hono/html";
import type { Action, Employee, EmployeePage } from "../contracts/employee.ts";
import type { Session } from "./sessions.ts";
import type { EmployeeDraft } from "./forms.ts";

/*
 * @file このファイルは社員一覧と登録・編集 form の2種類の画面を server-side HTML として作る。
 *
 * app.ts の handler が service の DTO と現在の session を渡す。利用者切替・検索・ページ移動・状態変更の表示を
 * ここで組み立て、HTTP route の判断、DB 操作、session の更新は持ち込まない。
 *
 * Hono の html helper で文字列を escape して断片を合成する。保存値を raw HTML にせず、編集 form へは
 * 読取時の version と session の CSRF を含める。操作の非表示は補助で、認可と状態の拒否はサーバーでも行う。
 */

/**
 * Hono の html helper が escape 済みとして扱う HTML 断片。
 *
 * 文字列の保存値は helper に escape させ、生成済みの断片を組み合わせる。raw は使わず、
 * DTO の値が markup へ変わる経路を views 内に限定する。
 */
type Markup = ReturnType<typeof html>;

/** 新規登録の失敗をformへ戻す契約。既存社員のversionや状態は上書きしない。 */
export interface RegistrationFeedback {
  message: string;
  draft: EmployeeDraft;
}

/** boolean属性を文字列falseで出さず、選択中のoptionだけへ付ける。 */
const option = (value: string, label: string, selected: string): Markup =>
  html`<option value="${value}" ${value === selected ? html` selected` : ""}>
    ${label}
  </option>`;

/** fixture切替の既定値を一度だけ解決し、templateで条件を繰り返さない。 */
const identitySelection = (session: Session | undefined) => {
  const actor = session?.actor;
  return {
    csrf: session?.csrf ?? "",
    userId: actor?.userId ?? "a-editor",
    tenantId: actor?.tenantId ?? "A",
    signedIn: Boolean(actor),
  };
};

/** fixture切替もCSRF付きPOSTで行う。会社への所属はサーバーが照合する。 */
const identityForm = (session: Session | undefined): Markup => {
  const selected = identitySelection(session);
  const users = [
    ["a-editor", "会社A・更新担当"],
    ["a-viewer", "会社A・閲覧者"],
    ["b-editor", "会社B・更新担当"],
    ["b-viewer", "会社B・閲覧者"],
  ] as const;
  return html`<section class="identity" aria-label="学習用の利用者切替">
    <div>
      <strong>合成利用者</strong>
      <p>実在の社員・認証情報は使いません。</p>
    </div>
    <form method="post" action="/fixture/session">
      <input type="hidden" name="csrf" value="${selected.csrf}" />
      <label for="fixture-user">利用者</label
      ><select id="fixture-user" name="userId">
        ${users.map(([value, label]) => option(value, label, selected.userId))}
      </select>
      <label for="fixture-tenant">会社</label
      ><select id="fixture-tenant" name="tenantId">
        ${option("A", "会社A", selected.tenantId)}${option("B", "会社B", selected.tenantId)}
      </select>
      <button type="submit" class="secondary">切り替える</button>
    </form>
    ${selected.signedIn ? html`<form method="post" action="/fixture/logout"><input type="hidden" name="csrf" value="${selected.csrf}" /><button class="quiet" type="submit">ログアウト</button></form>` : ""}
  </section>`;
};

/** 同じshellで一覧・form・拒否を表示し、実装用の情報は学習用footerへ限定する。 */
const layout = (title: string, body: Markup, session: Session | undefined): Markup =>
  html`<!doctype html>
    <html lang="ja">
      <head>
        <meta charset="utf-8" />
        <meta name="viewport" content="width=device-width,initial-scale=1" />
        <title>${title} | 社員名簿</title>
        <link rel="stylesheet" href="/style.css" />
      </head>
      <body>
        <header>
          <a class="brand" href="/employees">DIRECTORY <span>社員名簿</span></a
          ><span class="badge">02 / LAYERED</span>
        </header>
        <main>${body}${identityForm(session)}</main>
        <footer>ローカル学習用・合成データ / HTTP → 業務 → 保存</footer>
      </body>
    </html>`;

/** 状態は業務の在籍と保存状態を両方示し、退職と削除を混同させない。 */
const statusLabel = (employee: Employee): Markup =>
  html`<span class="status">${employee.status === "active" ? "在籍" : "退職"}</span
    >${employee.archived ? html`<span class="status archived">削除中</span>` : ""}`;

/** 検索変更ではpageを送らず先頭へ戻す。serviceで検証済みの条件だけを表示する。 */
const filters = (query: Record<string, string>): Markup => {
  const selected = {
    name: "",
    department: "",
    status: "all",
    archived: "hide",
    sort: "name",
    pageSize: "20",
    ...query,
  };
  return html`<form class="filters" method="get" action="/employees">
    <label
      >氏名<input name="name" value="${selected.name}" placeholder="氏名の一部"
    /></label>
    <label
      >部署<input
        name="department"
        value="${selected.department}"
        placeholder="部署名と完全一致"
    /></label>
    <label
      >在籍<select name="status">
        ${option("all", "すべて", selected.status)}${option("active", "在籍", selected.status)}${option("retired", "退職", selected.status)}
      </select></label
    >
    <label
      >削除状態<select name="archived">
        ${option("hide", "削除中を除く", selected.archived)}${option("only", "削除中だけ", selected.archived)}${option("all", "すべて", selected.archived)}
      </select></label
    >
    <label
      >並び順<select name="sort">
        ${option("name", "氏名順", selected.sort)}${option("department", "部署・氏名順", selected.sort)}
      </select></label
    >
    <label
      >件数<input
        type="number"
        name="pageSize"
        min="1"
        max="50"
        value="${selected.pageSize}"
    /></label>
    <button type="submit">検索する</button><a href="/employees">条件をリセット</a>
  </form>`;
};

/** ページ移動でも全filterを保持し、深いoffsetの上限を超えるリンクは出さない。 */
const pagination = (page: EmployeePage, query: Record<string, string>): Markup => {
  const params = new URLSearchParams(query);
  params.set("page", String(Math.max(1, page.page - 1)));
  const previous = `/employees?${params.toString()}`;
  params.set("page", String(page.page + 1));
  const next = `/employees?${params.toString()}`;
  return html`<nav class="pagination" aria-label="一覧ページ">
    ${page.page > 1 ? html`<a href="${previous}">← 前へ</a>` : html`<span aria-disabled="true">← 前へ</span>`}<span
      >${page.page}ページ / ${page.total}件</span
    >${page.hasNext && page.page < 1000 ? html`<a href="${next}">次へ →</a>` : html`<span aria-disabled="true">次へ →</span>`}
  </nav>`;
};

/** 行は画面に必要な自社DTOだけを表示する。内部membershipやsessionは含めない。 */
const employeeTable = (page: EmployeePage, role: "editor" | "viewer"): Markup =>
  html`<p class="hint" id="table-help">
      表を横にスクロールすると、版と操作を確認できます。
    </p>
    <div
      class="table-scroll"
      role="region"
      aria-label="社員一覧の横スクロール"
      aria-describedby="table-help"
      tabindex="0"
    >
      <table>
        <caption class="visually-hidden">
          社員一覧
        </caption>
        <thead>
          <tr>
            <th scope="col">社員番号</th>
            <th scope="col">氏名</th>
            <th scope="col">部署</th>
            <th scope="col">状態</th>
            <th scope="col">版</th>
            <th scope="col">操作</th>
          </tr>
        </thead>
        <tbody>
          ${page.items.map(
            (row) =>
              html`<tr>
                <td class="number">${row.employeeNumber}</td>
                <td><a href="/employees/${row.id}">${row.name}</a></td>
                <td>${row.department}</td>
                <td>${statusLabel(row)}</td>
                <td class="number">v${row.version}</td>
                <td>
                  <a href="/employees/${row.id}"
                    >${role === "editor" ? "詳細・編集 →" : "詳細を見る →"}</a
                  >
                </td>
              </tr>`,
          )}
        </tbody>
      </table>
      ${page.items.length ? "" : html`<p class="empty">条件に一致する社員はいません。</p>`}
    </div>`;

/** 更新担当だけに登録を案内する。非表示は認可の代わりではなくHTTPでも拒否する。 */
export const renderList = (
  session: Session,
  page: EmployeePage,
  query: Record<string, string>,
): Markup =>
  layout(
    "社員一覧",
    html` <div class="heading">
        <div>
          <p class="eyebrow">
            会社${session.actor?.tenantId} /
            ${session.actor?.role === "editor" ? "更新担当" : "閲覧者"}
          </p>
          <h1>社員名簿</h1>
          <p>所属と在籍状態を、ひとつの名簿で。</p>
        </div>
        ${session.actor?.role === "editor" ? html`<a class="button" href="/employees/new">＋ 社員を登録</a>` : ""}
      </div>
      <section class="card" aria-label="社員の検索と一覧">
        ${filters(query)}
        <p class="result">検索結果 <strong>${page.total}件</strong></p>
        ${employeeTable(page, session.actor?.role ?? "viewer")}${pagination(page, query)}
      </section>`,
    session,
  );

/** 退職者の部署と不変の番号をreadonlyにし、Unicode長さはサーバーで判定する。 */
const employeeFields = (
  employee: Employee | undefined,
  canEdit: boolean,
  draft?: EmployeeDraft,
): Markup => {
  const row = employee ?? {
    employeeNumber: "",
    name: "",
    department: "",
    ...draft,
    status: "active",
  };
  const canChangeDepartment = canEdit && row.status !== "retired";
  return html`<label for="employee-number"
      >社員番号${employee ? html`<span class="hint">登録後は変更できません</span>` : ""}</label
    >
    ${employee ? html`<input id="employee-number" value="${row.employeeNumber}" readonly />` : html`<input id="employee-number" name="employeeNumber" value="${row.employeeNumber}" required maxlength="20" pattern="[A-Za-z0-9-]+" placeholder="例 A025" />`}
    <label for="employee-name">氏名<span class="hint">1〜100文字</span></label
    ><input
      id="employee-name"
      name="name"
      value="${row.name}"
      required${canEdit ? "" : html` readonly`}
    />
    <label for="department"
      >部署<span class="hint">1〜80文字 / 退職中は変更不可</span></label
    ><input
      id="department"
      name="department"
      value="${row.department}"
      required${canChangeDepartment ? "" : html` readonly`}
    />`;
};

/** 意図しない削除を避け、archive/restoreには個別の確認checkboxを要求する。 */
const actionForm = (employee: Employee, action: Action, csrf: string): Markup => {
  const labels = {
    retire: "退職にする",
    reinstate: "復職させる",
    archive: "論理削除する",
    restore: "削除を取り消す",
  };
  const confirm = action === "archive" || action === "restore";
  return html`<form
    class="state-form"
    method="post"
    action="/employees/${employee.id}/${action}"
  >
    <input type="hidden" name="csrf" value="${csrf}" /><input
      type="hidden"
      name="version"
      value="${employee.version}"
    />${confirm ? html`<label class="confirmation"><input type="checkbox" name="confirm" value="yes" required />${labels[action]}ことを確認しました</label>` : ""}<button
      type="submit"
      class="secondary"
    >
      ${labels[action]}
    </button>
  </form>`;
};

/** 保存状態に応じた操作だけを案内する。復元後も退職なので復職は別の操作になる。 */
const stateActions = (session: Session, employee: Employee): Markup => {
  let actions: Action[] = ["retire"];
  if (employee.status === "retired") actions = ["reinstate", "archive"];
  if (employee.archived) actions = ["restore"];
  return html`<section class="card">
    <h2>在籍・削除の操作</h2>
    <p class="hint">退職と削除は別の状態です。削除の取消しだけでは復職しません。</p>
    ${actions.map((action) => actionForm(employee, action, session.csrf))}
  </section>`;
};

/** 登録/編集の見出しと状態をまとめ、formの条件から表示条件を分ける。 */
const employeeHeading = (session: Session, employee: Employee | undefined): Markup => {
  const title = employee ? "社員の詳細・編集" : "社員を登録";
  return html`<a class="back" href="/employees">← 社員一覧へ</a>
    <div class="heading">
      <div>
        <p class="eyebrow">会社${session.actor?.tenantId}</p>
        <h1>${title}</h1>
        ${employee ? html`<p>${statusLabel(employee)} <span class="number">v${employee.version}</span></p>` : html`<p>登録後の社員番号と会社は変更できません。</p>`}
      </div>
    </div>`;
};

/** hidden versionは読んだ版のまま送り、後から取得した版で上書きしない。 */
const employeeForm = (
  session: Session,
  employee: Employee | undefined,
  draft?: EmployeeDraft,
): Markup => {
  const canEdit = session.actor?.role === "editor" && !employee?.archived;
  const action = employee ? `/employees/${employee.id}` : "/employees";
  const label = employee ? "変更を保存" : "登録する";
  return html`<section class="card">
    <h2>基本情報</h2>
    <form class="employee-form" method="post" action="${action}">
      <input
        type="hidden"
        name="csrf"
        value="${session.csrf}"
      />${employee ? html`<input type="hidden" name="version" value="${employee.version}" />` : ""}
      ${employeeFields(employee, canEdit, draft)}${canEdit ? html`<button type="submit">${label}</button>` : html`<p class="hint">この状態・権限では編集できません。</p>`}
    </form>
  </section>`;
};

/** 登録と編集を同じform構造で提供し、viewerと削除中の値は読取専用にする。 */
export const renderEmployee = (
  session: Session,
  employee?: Employee,
  feedback?: RegistrationFeedback,
): Markup => {
  const isEditor = session.actor?.role === "editor";
  const title = employee ? "社員の詳細・編集" : "社員を登録";
  return layout(
    title,
    html`${employeeHeading(session, employee)}
      ${
        feedback && !employee
          ? html`<section class="card error form-feedback" role="alert">
              <h2>登録できませんでした</h2>
              <p>${feedback.message}</p>
              <p>有効な入力項目は保持しています。内容を修正して再登録してください。</p>
            </section>`
          : ""
      }
      <div class="detail-grid">
        ${employeeForm(session, employee, employee ? undefined : feedback?.draft)}${isEditor && employee ? stateActions(session, employee) : ""}
      </div>`,
    session,
  );
};

/** 未選択は想定した開始状態として案内する。HTTPの401と社員非表示は呼出元で維持する。 */
export const renderWelcome = (session: Session | undefined): Markup =>
  layout(
    "利用者を選択",
    html`<section class="card">
      <h1>学習用の利用者を選んで開始</h1>
      <p>下の会社と利用者を選び、「切り替える」を押すと社員名簿を開けます。</p>
    </section>`,
    session,
  );

/** 入力や内部例外を反射せず、再読込・利用者再選択の経路を残す。 */
export const renderError = (message: string, status: number, session?: Session): Markup =>
  layout(
    "操作を確認",
    html`<section class="card error" role="alert">
      <p class="eyebrow">${status}</p>
      <h1>操作を確認してください</h1>
      <p>${message}</p>
      <a class="button secondary" href="/employees">一覧を読み直す</a>
    </section>`,
    session,
  );
