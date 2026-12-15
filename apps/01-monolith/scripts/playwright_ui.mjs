import assert from "node:assert/strict";
import { spawn, execFileSync } from "node:child_process";
import { once } from "node:events";
import { createWriteStream } from "node:fs";
import { createServer } from "node:net";
import { access, mkdir, mkdtemp, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { dirname, join, relative, resolve } from "node:path";
import { fileURLToPath } from "node:url";

/*
このファイルは browser containment policy を満たす使い捨て VM 内だけで実行する UI 検証の入口。

Makefile の test-ui から呼ばれ、合成 DB と app process を用意して各画面を操作し、結果と screenshot を
cache に保存する。通信先は教材の loopback origin に絞るが、それだけで VM の隔離を代替しない。

host 実行は禁止。現時点では適合する VM がなく、このファイルの存在を UI 検証の実施済み証拠としない。
VM に渡す公開 fixture の選別と、home / repository / 認証情報・host / LAN / metadata の遮断は別途必要。
*/

const scriptDirectory = dirname(fileURLToPath(import.meta.url));
const appDirectory = resolve(scriptDirectory, "..");
const repositoryRoot = resolve(appDirectory, "../..");
const binaryPath = join(appDirectory, ".build", "library");
const report = {
  startedAt: new Date().toISOString(),
  checks: [],
  consoleErrors: [],
  expectedConsoleErrors: [],
  pageErrors: [],
  failedRequests: [],
  blockedRequests: [],
  evidence: [],
  failures: [],
};
const expectedNotFoundPages = new Set();

function assertCheck(condition, message) {
  assert.ok(condition, message);
}

async function availableLoopbackPort() {
  const listener = createServer();
  await new Promise((resolveListen, rejectListen) => {
    listener.once("error", rejectListen);
    listener.listen(0, "127.0.0.1", resolveListen);
  });
  const { port } = listener.address();
  await new Promise((resolveClose, rejectClose) => {
    listener.close((error) => (error ? rejectClose(error) : resolveClose()));
  });
  return port;
}

async function waitForApp(server, baseUrl) {
  const deadline = Date.now() + 10_000;
  let lastError;
  while (Date.now() < deadline) {
    if (server.spawnError) {
      throw new Error(`Could not start test app: ${server.spawnError.message}`);
    }
    if (server.exitCode !== null) {
      throw new Error(`Test app exited during startup with code ${server.exitCode}`);
    }
    try {
      const response = await fetch(`${baseUrl}/healthz`, {
        signal: AbortSignal.timeout(1_000),
      });
      if (response.status === 204) {
        return;
      }
    } catch (error) {
      lastError = error;
    }
    await new Promise((resolveDelay) => setTimeout(resolveDelay, 100));
  }
  throw new Error(
    `Test app did not become healthy within 10 seconds: ${lastError?.message ?? "no response"}`,
  );
}

async function waitForExit(server, timeoutMs, signal) {
  if (server.exitCode !== null || server.signalCode !== null) {
    return true;
  }
  let timer;
  const exitEvent = once(server, "exit").then(
    () => true,
    () => false,
  );
  if (signal) {
    server.kill(signal);
  }
  const result = await Promise.race([
    exitEvent,
    new Promise((resolveTimeout) => {
      timer = setTimeout(() => resolveTimeout(false), timeoutMs);
    }),
  ]);
  clearTimeout(timer);
  return result;
}

async function stopApp(server) {
  if (server.exitCode !== null || server.signalCode !== null || server.spawnError) {
    return true;
  }
  const stopped = await waitForExit(server, 8_000, "SIGTERM");
  if (stopped) {
    return true;
  }
  await waitForExit(server, 2_000, "SIGKILL");
  return server.exitCode !== null || server.signalCode !== null;
}

function inspectCounts(dataDirectory) {
  const output = execFileSync(binaryPath, ["-mode", "inspect", "-data", dataDirectory], {
    cwd: appDirectory,
    encoding: "utf8",
    stdio: ["ignore", "pipe", "pipe"],
  });
  return JSON.parse(output);
}

function recordCheck(name) {
  report.checks.push({ name, status: "passed" });
}

async function chooseMember(page, baseUrl, memberId, label) {
  await page.goto(baseUrl);
  await page.getByLabel("合成利用者").selectOption(memberId);
  await page.getByRole("button", { name: "切り替える" }).click();
  await assertCheck(
    (await page.locator(".session").innerText()).includes(label),
    `Selected fixture label was not rendered: ${label}`,
  );
}

async function saveScreenshot(page, evidenceDirectory, name) {
  const screenshotPath = join(evidenceDirectory, `${name}.png`);
  await page.screenshot({ path: screenshotPath, fullPage: true });
  report.evidence.push(relative(evidenceDirectory, screenshotPath));
}

function observePage(page, origin) {
  page.on("console", (message) => {
    if (message.type() === "error") {
      const messageText = message.text();
      if (
        expectedNotFoundPages.has(page.url()) &&
        messageText.includes("status of 404 (Not Found)")
      ) {
        report.expectedConsoleErrors.push(messageText);
      } else {
        report.consoleErrors.push(messageText);
      }
    }
  });
  page.on("pageerror", (error) => report.pageErrors.push(error.message));
  page.on("requestfailed", (request) => {
    report.failedRequests.push({
      url: request.url(),
      error: request.failure()?.errorText ?? "unknown request failure",
    });
  });
  page.on("request", (request) => {
    if (new URL(request.url()).origin !== origin) {
      report.blockedRequests.push(request.url());
    }
  });
}

async function createContext(browser, origin) {
  const context = await browser.newContext({
    acceptDownloads: false,
    serviceWorkers: "block",
  });
  await context.route("**/*", (route) => {
    if (new URL(route.request().url()).origin === origin) {
      return route.continue();
    }
    report.blockedRequests.push(route.request().url());
    return route.abort("blockedbyclient");
  });
  return context;
}

async function exerciseBookCrud(page, evidenceDirectory) {
  await page.getByLabel("タイトル").fill("Playwright確認用の架空本");
  await page.getByLabel("著者").fill("架空テスト著者");
  await page.getByRole("button", { name: "蔵書を登録する" }).click();
  await page.waitForURL(/\/books\/\d+$/);
  const createdBookPath = new URL(page.url()).pathname;
  await page.getByRole("heading", { name: "Playwright確認用の架空本" }).waitFor();

  const editForm = page.locator(`form[action="${createdBookPath}"]`);
  await editForm.locator('input[name="title"]').fill("Playwright更新後の架空本");
  await editForm.locator('input[name="author"]').fill("更新後の架空著者");
  await editForm.getByRole("button", { name: "変更を保存する" }).click();
  await page.getByRole("heading", { name: "Playwright更新後の架空本" }).waitFor();
  await saveScreenshot(page, evidenceDirectory, "book-updated");

  const deleteForm = page.locator(`form[action="${createdBookPath}/delete"]`);
  await deleteForm.getByLabel("この蔵書を削除することを確認しました").check();
  await deleteForm.getByRole("button", { name: "この蔵書を削除する" }).click();
  await page.waitForURL(new URL("/", page.url()).href);
  const remainingBook = page.locator("article").filter({ hasText: "Playwright更新後の架空本" });
  assertCheck(
    (await remainingBook.count()) === 0,
    "Deleted synthetic book still appears in the catalogue",
  );
  recordCheck("Alice can create, update, and delete a synthetic book through the UI");
}

async function exerciseLoanFlow(page, evidenceDirectory) {
  const seedBook = page.locator("article").filter({ hasText: "小さな図書館の設計" });
  await seedBook.getByRole("button", { name: "この本を借りる" }).click();
  await page.waitForURL(/\/loans\/[A-Z2-7]+$/);
  const loanPath = new URL(page.url()).pathname;
  await page.getByRole("heading", { name: "貸出中" }).waitFor();
  await saveScreenshot(page, evidenceDirectory, "loan-active");
  await page.getByRole("button", { name: "この本を返す" }).click();
  await page.getByRole("heading", { name: "返却済み" }).waitFor();
  await saveScreenshot(page, evidenceDirectory, "loan-returned");
  recordCheck("Alice can borrow a seeded book, view its detail, and return it");
  return loanPath;
}

async function verifyOtherUserCannotAccessLoan(browser, origin, baseUrl, loanPath) {
  const context = await createContext(browser, origin);
  try {
    const page = await context.newPage();
    observePage(page, origin);
    await chooseMember(page, baseUrl, "bob", "利用者B");
    const csrf = await page.locator('form[action="/session"] input[name="csrf"]').inputValue();
    expectedNotFoundPages.add(`${baseUrl}${loanPath}`);
    const loanResponse = await page.goto(`${baseUrl}${loanPath}`);
    assertCheck(loanResponse?.status() === 404, "Another user could read Alice's loan");
    assertCheck(
      !(await page.locator("body").innerText()).includes("小さな図書館の設計"),
      "Denied loan page exposed the book title",
    );
    const deniedReturn = await page.request.post(`${baseUrl}${loanPath}/return`, {
      form: { csrf },
    });
    assertCheck(deniedReturn.status() === 404, "Another user could return Alice's loan");
    assertCheck(
      !(await deniedReturn.text()).includes("小さな図書館の設計"),
      "Denied return response exposed Alice's loan data",
    );
    recordCheck("Bob cannot read or return Alice's loan");
  } finally {
    await context.close();
  }
}

async function verifyAnonymousCannotCreateBook(browser, origin, baseUrl, dataDirectory) {
  const context = await createContext(browser, origin);
  try {
    const page = await context.newPage();
    observePage(page, origin);
    await page.goto(baseUrl);
    const csrf = await page.locator('form[action="/session"] input[name="csrf"]').inputValue();
    const countsBeforeWrite = inspectCounts(dataDirectory);
    const response = await page.request.post(`${baseUrl}/books`, {
      form: {
        csrf,
        title: "Anonymous write attempt",
        author: "Not permitted",
      },
    });
    assertCheck(response.status() === 401, "Anonymous book creation was not rejected");
    assert.deepEqual(
      inspectCounts(dataDirectory),
      countsBeforeWrite,
      "Anonymous book creation changed the temporary database",
    );
    recordCheck("Anonymous book creation is rejected without changing the database");
  } finally {
    await context.close();
  }
}

async function verifyReadOnlyCannotMutate(
  browser,
  origin,
  baseUrl,
  dataDirectory,
  evidenceDirectory,
) {
  const context = await createContext(browser, origin);
  try {
    const page = await context.newPage();
    observePage(page, origin);
    await chooseMember(page, baseUrl, "viewer", "見学者（読取のみ）");
    assertCheck(
      (await page.getByRole("heading", { name: "蔵書を登録する" }).count()) === 0,
      "Read-only fixture sees the book creation form",
    );
    await page.goto(`${baseUrl}/books/1`);
    assertCheck(
      (await page.locator('form[action="/books/1"]').count()) === 0 &&
        (await page.locator('form[action="/books/1/delete"]').count()) === 0,
      "Read-only fixture sees book mutation forms",
    );
    await saveScreenshot(page, evidenceDirectory, "catalogue-viewer");
    const csrf = await page.locator('form[action="/session"] input[name="csrf"]').inputValue();
    const countsBeforeWrite = inspectCounts(dataDirectory);
    const deniedUpdate = await page.request.post(`${baseUrl}/books/1`, {
      form: {
        csrf,
        title: "Unauthorized update",
        author: "Not permitted",
      },
    });
    assertCheck(deniedUpdate.status() === 403, "Read-only book update was not rejected");
    const deniedDelete = await page.request.post(`${baseUrl}/books/1/delete`, {
      form: { csrf, confirm: "yes" },
    });
    assertCheck(deniedDelete.status() === 403, "Read-only book deletion was not rejected");
    assert.deepEqual(
      inspectCounts(dataDirectory),
      countsBeforeWrite,
      "Read-only book mutations changed the temporary database",
    );
    await page.goto(`${baseUrl}/books/1`);
    await page.getByRole("heading", { name: "小さな図書館の設計" }).waitFor();
    recordCheck("Read-only fixture sees no write controls and cannot mutate books");
  } finally {
    await context.close();
  }
}

function assertBrowserDiagnosticsAreClean() {
  assert.deepEqual(
    report.blockedRequests,
    [],
    "The app attempted requests outside its local origin",
  );
  assert.deepEqual(report.consoleErrors, [], "Browser console reported errors");
  assert.deepEqual(report.pageErrors, [], "Browser page raised JavaScript errors");
  assert.deepEqual(report.failedRequests, [], "Browser reported failed requests");
  recordCheck("Browser requests and runtime diagnostics are clean");
}

async function runUiChecks(browser, baseUrl, dataDirectory, evidenceDirectory) {
  const origin = new URL(baseUrl).origin;
  const contexts = [];
  try {
    const aliceContext = await createContext(browser, origin);
    contexts.push(aliceContext);
    const alicePage = await aliceContext.newPage();
    observePage(alicePage, origin);
    await chooseMember(alicePage, baseUrl, "alice", "利用者A");
    await alicePage.getByRole("heading", { name: "蔵書一覧" }).waitFor();
    await saveScreenshot(alicePage, evidenceDirectory, "catalogue-alice");
    recordCheck("Alice can select a fixture and view the catalogue");
    await exerciseBookCrud(alicePage, evidenceDirectory);
    const loanPath = await exerciseLoanFlow(alicePage, evidenceDirectory);

    await verifyOtherUserCannotAccessLoan(browser, origin, baseUrl, loanPath);
    await verifyAnonymousCannotCreateBook(browser, origin, baseUrl, dataDirectory);
    await verifyReadOnlyCannotMutate(browser, origin, baseUrl, dataDirectory, evidenceDirectory);
    assertBrowserDiagnosticsAreClean();
  } finally {
    await Promise.all(contexts.map((context) => context.close()));
  }
}

async function main() {
  await mkdir(join(repositoryRoot, ".cache"), { recursive: true });
  const evidenceDirectory = await mkdtemp(join(repositoryRoot, ".cache", "playwright-ui-"));
  const dataDirectory = await mkdtemp(join(tmpdir(), "01-monolith-playwright-"));
  const serverLogPath = join(evidenceDirectory, "server.log");
  const serverLog = createWriteStream(serverLogPath);
  let server;
  let browser;
  let dataRemoved = false;
  try {
    if (process.env.PLAYWRIGHT_HOST_APPROVED !== "1") {
      throw new Error(
        "Set PLAYWRIGHT_HOST_APPROVED=1 only after explicitly approving host Playwright for this run.",
      );
    }
    let chromium;
    try {
      ({ chromium } = await import("playwright"));
    } catch (error) {
      throw new Error(`Local Playwright package is unavailable: ${error.message}`);
    }
    const port = await availableLoopbackPort();
    const baseUrl = `http://127.0.0.1:${port}`;
    server = spawn(
      binaryPath,
      ["-mode", "serve", "-listen", `127.0.0.1:${port}`, "-data", dataDirectory],
      {
        cwd: appDirectory,
        stdio: ["ignore", "pipe", "pipe"],
      },
    );
    server.on("error", (error) => {
      server.spawnError = error;
    });
    server.stdout.pipe(serverLog);
    server.stderr.pipe(serverLog);
    await waitForApp(server, baseUrl);
    const chromiumOptions = { headless: true };
    if (process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH) {
      chromiumOptions.executablePath = resolve(process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH);
      await access(chromiumOptions.executablePath);
    }
    browser = await chromium.launch(chromiumOptions);
    await runUiChecks(browser, baseUrl, dataDirectory, evidenceDirectory);
  } catch (error) {
    report.failures.push(error instanceof Error ? error.message : String(error));
    process.exitCode = 1;
  } finally {
    if (browser) {
      await browser.close().catch((error) => {
        report.failures.push(`Failed to close Playwright browser: ${error.message}`);
      });
    }
    if (server) {
      const stopped = await stopApp(server).catch((error) => {
        report.failures.push(`Failed to stop test app: ${error.message}`);
        return false;
      });
      if (stopped) {
        try {
          await rm(dataDirectory, { recursive: true, force: true });
          dataRemoved = true;
        } catch (error) {
          report.failures.push(
            `Failed to remove temporary data at ${dataDirectory}: ${error.message}`,
          );
        }
      } else {
        report.failures.push(`Test app did not stop; temporary data retained at ${dataDirectory}`);
      }
    } else {
      try {
        await rm(dataDirectory, { recursive: true, force: true });
        dataRemoved = true;
      } catch (error) {
        report.failures.push(
          `Failed to remove temporary data at ${dataDirectory}: ${error.message}`,
        );
      }
    }
    serverLog.end();
    report.dataDirectoryRemoved = dataRemoved;
    report.finishedAt = new Date().toISOString();
    report.evidenceDirectory = evidenceDirectory;
    await writeFile(join(evidenceDirectory, "report.json"), `${JSON.stringify(report, null, 2)}\n`);
    console.log(`Playwright evidence: ${evidenceDirectory}`);
    console.log(`Report: ${join(evidenceDirectory, "report.json")}`);
    if (report.failures.length > 0) {
      console.error(report.failures.join("\n"));
      process.exitCode = 1;
    }
  }
}

await main();
