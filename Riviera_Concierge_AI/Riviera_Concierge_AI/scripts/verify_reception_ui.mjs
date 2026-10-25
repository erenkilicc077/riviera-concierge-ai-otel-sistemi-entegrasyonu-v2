/**
 * Optional real-browser checks. Requires Node.js and Playwright (development only).
 * Starts a temporary local Python API; does not call n8n/NVIDIA or use real data.
 */
import assert from "node:assert/strict";
import {spawn} from "node:child_process";
import {once} from "node:events";
import {mkdtemp, readFile, rm, mkdir, writeFile} from "node:fs/promises";
import {tmpdir} from "node:os";
import path from "node:path";
import {fileURLToPath} from "node:url";
import {createRequire} from "node:module";

const require = createRequire(import.meta.url);
const {chromium} = require("playwright");
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
if (process.argv.includes("--record")) await rm(path.join(root,"docs","UI_VALIDATION.json"),{force:true});
const folder = await mkdtemp(path.join(tmpdir(), "riviera-ui-"));
const database = path.join(folder, "ui.db");
const checks = [];
const python = process.env.PYTHON || "python3";
const source = [
  "import os",
  "from http.server import ThreadingHTTPServer",
  "from app.domain import Concierge",
  "from app.server import make_handler",
  "server = ThreadingHTTPServer(('127.0.0.1', 0), make_handler(Concierge(os.environ['DATABASE_PATH'])))",
  "print(server.server_port, flush=True)",
  "server.serve_forever()",
].join("\n");
const server = spawn(python, ["-u", "-c", source], {cwd:root, env:{...process.env, DATABASE_PATH:database}, stdio:["ignore","pipe","pipe"]});
let browser, page, token = "";
try {
  const port = await Promise.race([
    new Promise((resolve, reject) => {
      let output = "";
      server.stdout.on("data", (chunk) => {
        output += String(chunk);
        if (output.includes("\n")) resolve(Number(output.trim().split("\n")[0]));
      });
      server.once("exit", (code) => reject(new Error("Temporary API exited with status " + code)));
    }),
    new Promise((_, reject) => { const timer = setTimeout(() => reject(new Error("Temporary API startup timed out.")), 10000); timer.unref(); }),
  ]);
  const base = "http://127.0.0.1:" + port;
  token = (await readFile(path.join(folder, "ui.reception-key"), "utf8")).trim();
  async function request(route, body, staff = false) {
    const headers = {"Content-Type":"application/json"};
    if (staff) headers.Authorization = "Bearer " + token;
    const response = await fetch(base + route, {method:body === undefined ? "GET" : "POST", headers,
      body:body === undefined ? undefined : JSON.stringify(body)});
    assert.ok(response.ok, route + " returned " + response.status);
    return response.json();
  }
  const dates = (await request("/demo-examples")).free_stay;
  const fixtures = [];
  async function createGuest(alias, index = 0) {
    const sid = "browser-" + crypto.randomUUID();
    const available = await request("/availability", {session_id:sid, ...dates});
    const item = await request("/requests", {session_id:sid, quote_id:available.options[index].quote_id,
      guest_alias:alias, confirmed:true});
    return {item, sid};
  }
  for (const [i, alias] of ["DemoGuest","DemoLena","DemoDeniz","DemoAlex","DemoAda"].entries()) {
    fixtures.push(await createGuest(alias, i % 3));
  }
  for (const [index, decision] of [[3,"approve"],[4,"reject"]]) {
    await request("/reception/api/requests/" + fixtures[index].item.request_id + "/decision",
      {decision, expected_version:1, reason:"Synthetic demonstration decision."}, true);
  }
  browser = await chromium.launch({headless:true,
    ...(process.env.CHROMIUM_PATH ? {executablePath:process.env.CHROMIUM_PATH} : {}),
    ...(process.env.CHROMIUM_ARGS_JSON ? {args:JSON.parse(process.env.CHROMIUM_ARGS_JSON)} : {})});
  page = await browser.newPage({viewport:{width:1536,height:1100}, deviceScaleFactor:1});
  const runtimeErrors = [];
  page.on("pageerror", (error) => runtimeErrors.push(error.message));
  page.on("console", (message) => {
    if (message.type() === "error" && /Content Security Policy|Refused to|SyntaxError/.test(message.text())) runtimeErrors.push(message.text());
  });
  page.on("request", (req) => {
    const url = new URL(req.url());
    assert.ok(!(url.pathname + url.search).includes(token), "Credential appeared in a request URL.");
  });
  await page.goto(base + "/reception#token=" + token);
  await page.locator("#app-view").waitFor({state:"visible"});
  assert.equal(new URL(page.url()).hash, "");
  assert.equal(await page.evaluate(() => localStorage.length + sessionStorage.length), 0);
  checks.push("fragment_login_and_no_persistent_token_storage");
  assert.equal(await page.locator("#count-pending").textContent(), "3");
  assert.equal(await page.locator("#count-approved").textContent(), "1");
  assert.equal(await page.locator("#count-rejected").textContent(), "1");
  checks.push("queue_counts_and_initial_filter");

  const first = fixtures[0];
  await page.locator('tr[data-request-id="' + first.item.request_id + '"] .row-open').click();
  await page.locator("#detail-alias").filter({hasText:"DemoGuest"}).waitFor();
  await page.locator("#decision-reason").fill("Geliş tarihi ve demo teklif kontrol edildi.");
  if (process.env.UI_SCREENSHOT_DIR) {
    await mkdir(process.env.UI_SCREENSHOT_DIR, {recursive:true});
    await page.screenshot({path:path.join(process.env.UI_SCREENSHOT_DIR,"reception-desktop.png"), fullPage:true});
  }
  await page.locator("#approve-button").click();
  await page.locator("#decision-dialog").waitFor({state:"visible"});
  assert.match(await page.locator("#confirm-summary").textContent(), /7.500/);
  await page.locator("#confirm-decision").click();
  await page.waitForFunction(() => document.getElementById("detail-status").textContent === "Onaylandı");
  assert.match(await page.locator("#decision-result").textContent(), /Geliş tarihi/);
  assert.equal(await page.locator("#history-list li").count(), 2);
  checks.push("approval_confirmation_and_recorded_history");
  const guestView = await request("/requests/" + first.item.request_id + "?session_id=" + first.sid);
  assert.equal(guestView.status, "approved_demo");
  assert.equal(guestView.inventory_reserved, false);
  assert.ok(!JSON.stringify(guestView).includes("Geliş tarihi"));
  checks.push("guest_status_updates_without_exposing_staff_note");

  await page.locator('.tab[data-status="approved_demo"]').click();
  await page.locator('tr[data-request-id="' + first.item.request_id + '"]').waitFor();
  checks.push("filter_after_decision");
  if (process.env.UI_SCREENSHOT_DIR) {
    await page.screenshot({path:path.join(process.env.UI_SCREENSHOT_DIR,"reception-approved.png"), fullPage:true});
  }
  await page.locator('.tab[data-status="pending_review_demo"]').click();
  const second = fixtures[1];
  await page.locator('tr[data-request-id="' + second.item.request_id + '"] .row-open').click();
  await page.waitForFunction(() => document.getElementById("detail-alias").textContent === "DemoLena");
  await page.locator("#decision-reason").fill("Demo: talep personel tarafından reddedildi.");
  await page.locator("#reject-button").click();
  await page.locator("#confirm-decision").click();
  await page.waitForFunction(() => document.getElementById("detail-status").textContent === "Reddedildi");
  assert.equal((await request("/requests/" + second.item.request_id + "?session_id=" + second.sid)).status, "rejected_demo");
  checks.push("rejection_confirmation_and_guest_status");

  await page.locator("#demo-button").click();
  await page.waitForFunction(() => document.getElementById("detail-alias").textContent === "PanelDemo");
  checks.push("synthetic_example_button");
  const hostileAlias = '<img src=x onerror="window.rivieraXss=1">';
  const hostile = await createGuest(hostileAlias);
  await page.locator("#refresh-button").click();
  await page.locator('tr[data-request-id="' + hostile.item.request_id + '"] .row-open').click();
  await page.waitForFunction((alias) => document.getElementById("detail-alias").textContent === alias, hostileAlias);
  assert.equal(await page.locator("#detail-alias img").count(), 0);
  assert.equal(await page.evaluate(() => window.rivieraXss), undefined);
  checks.push("untrusted_alias_rendered_as_text");

  await page.locator("#logout-button").click();
  await page.locator("#login-view").waitFor({state:"visible"});
  assert.equal(await page.locator("#detail-alias").textContent(), "");
  assert.equal(await page.locator("#history-list li").count(), 0);
  await page.locator("#access-key").fill("incorrect");
  await page.locator("#login-button").click();
  await page.locator("#login-error").waitFor({state:"visible"});
  assert.equal(await page.locator("#app-view").isVisible(), false);
  checks.push("logout_clears_details_and_wrong_key_is_rejected");

  await page.goto(base + "/reception#token=" + token);
  await page.locator("#app-view").waitFor({state:"visible"});
  await page.setViewportSize({width:390,height:844});
  await page.locator('tr[data-request-id="' + fixtures[2].item.request_id + '"] .row-open').click();
  await page.waitForFunction(() => document.getElementById("detail-alias").textContent === "DemoDeniz");
  const overflow = await page.evaluate(() => ({
    width:document.documentElement.scrollWidth, viewport:innerWidth,
    elements:[...document.querySelectorAll("body *")].filter((element) => {
      const rect=element.getBoundingClientRect();
      return rect.width && rect.right>innerWidth+1 && !element.closest(".table-wrap");
    }).slice(0,12).map((element) => ({tag:element.tagName,id:element.id,css:element.className,right:Math.round(element.getBoundingClientRect().right)}))
  }));
  assert.ok(overflow.width <= overflow.viewport, "Mobile viewport overflows: " + JSON.stringify(overflow));
  if (process.env.UI_SCREENSHOT_DIR) {
    await page.screenshot({path:path.join(process.env.UI_SCREENSHOT_DIR,"reception-mobile.png"), fullPage:true});
  }
  checks.push("mobile_layout_without_page_overflow");
  await page.reload();
  await page.locator("#login-view").waitFor({state:"visible"});
  assert.equal(await page.locator("#app-view").isVisible(), false);
  checks.push("reload_requires_new_login");
  assert.deepEqual(runtimeErrors, []);
  checks.push("no_browser_runtime_or_csp_errors");

  const report = {ok:true, validated_at_utc:new Date().toISOString(), browser:"Chromium " + browser.version(),
    desktop_viewport:"1536x1100", mobile_viewport:"390x844", checks,
    live_n8n_test:false, live_nvidia_inference:false, data:"Temporary synthetic records only."};
  if (process.argv.includes("--record")) await writeFile(path.join(root,"docs","UI_VALIDATION.json"), JSON.stringify(report,null,2) + "\n");
  process.stdout.write(JSON.stringify(report,null,2) + "\n");
} catch (error) {
  if (page && process.env.UI_SCREENSHOT_DIR) {
    await mkdir(process.env.UI_SCREENSHOT_DIR, {recursive:true});
    await page.screenshot({path:path.join(process.env.UI_SCREENSHOT_DIR,"reception-failure.png"), fullPage:true}).catch(() => {});
  }
  const message = String(error.stack || error).replaceAll(token || "never-a-token", "[redacted]");
  process.stderr.write(message + "\n");
  process.exitCode = 1;
} finally {
  if (browser) await browser.close();
  const exited = once(server, "exit");
  server.kill("SIGTERM");
  await Promise.race([exited, new Promise((resolve) => { const timer = setTimeout(resolve,3000); timer.unref(); })]);
  await rm(folder,{recursive:true,force:true});
}
