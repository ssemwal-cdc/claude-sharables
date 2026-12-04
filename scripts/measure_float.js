// Measures the floating header in a real browser. NOT part of the build: it needs Chromium
// and Playwright, neither of which validate.py may assume. That is about the gate, not
// about your session: the cloud image ships Chromium at /opt/pw-browsers and playwright
// in $(npm root -g). Probe before you claim this cannot run, because a read that never
// ran is unknown, never absent. Run it by hand after touching
// dash-band-track, dash-float-css or anything about the page's height:
//
//   NODE_PATH=$(npm root -g) node scripts/measure_float.js
//   CHROME_PATH=/path/to/chrome NODE_PATH=... node scripts/measure_float.js   # if the
//                                                                            # default fails
//   NODE_PATH=$(npm root -g) node scripts/measure_float.js --shots [dir]
//
// With --shots it also captures the three screens at 390px, 1200px and 1600px, in light and
// in dark. The three screens are the two dashboards and docs/onboarding.html. The default dir
// is .claude/shots, which .gitignore excludes, because a binary baseline rots and nothing
// reads it. D81, device usability check, is the rule the capture pass serves.
//
// It exists because everything this feature claims is positional, and position is the one
// thing the static checks in test_skill_code.py cannot see. The repo has twice shipped a
// pinned bar that was never pinned - #bar on .bar with zero travel, then #bar in a frame
// that turned out not to scroll - and both times the CSS read correctly. Only a measurement
// catches that, so this reproduces the host arrangement rather than describing it: the
// widget in a cross-origin iframe sized to its own content, with the parent doing the
// scrolling. Cross-origin matters - same-origin would let the frame read the parent, which
// it cannot do in the real host. The content-sized frame is what removes its scrollport and
// so what makes CSS sticky inert; suiteInternalScroll at the bottom measures the opposite
// arrangement too, because the band maths has to hold whichever side scrolls.
const http = require("http");
const fs = require("fs");
const path = require("path");
const os = require("os");
const crypto = require("crypto");
const { execFileSync } = require("child_process");

const REPO = path.resolve(__dirname, "..");
const VH = 760;
const SHOT_WIDTHS = [390, 1200, 1600];
const SHOT_SCHEMES = ["light", "dark"];
const SHOT_DEFAULT = ".claude/shots";
const PLUGINS = [
  { label: "procore", file: "pc.html", log: "_procore_review_log.json",
    dir: "plugins/procore-open-items-review/skills/procore-open-items-review/assets" },
  { label: "netsuite", file: "ns.html", log: "_netsuite_review_log.json",
    dir: "plugins/netsuite-approval-review/skills/netsuite-approval-double-check/assets" },
];

// --shots takes an optional directory. A bare --shots uses SHOT_DEFAULT.
function shotsDir(argv) {
  const i = argv.indexOf("--shots");
  if (i < 0) return null;
  const next = argv[i + 1];
  return path.resolve(REPO, next && !next.startsWith("--") ? next : SHOT_DEFAULT);
}
const SHOTS = shotsDir(process.argv.slice(2));

let fails = 0;
const ck = (n, ok, d) => { if (!ok) fails++; console.log((ok ? "  ok  " : "  FAIL") + "  " + n + (d ? "   [" + d + "]" : "")); };

// ---- the CDN, offline ---------------------------------------------------------------------
// A pinned shell loads dashboard.css and dashboard.js from cdn.jsdelivr.net with an integrity
// hash. This run answers those requests from the working tree and adds the CORS header a real
// CDN sends, so Chromium checks the hash against the files as they stand and needs no network.
// A shell edited without a new pin therefore fails here the way it fails for a reader.
const CDN_URL = /^https:\/\/cdn\.jsdelivr\.net\/gh\/ssemwal-cdc\/claude-sharables@[0-9a-f]{40}\/(plugins\/[^?#]+\/assets\/dashboard\.(css|js))$/;
function routeCdn(route) {
  const m = CDN_URL.exec(route.request().url());
  const file = m && path.join(REPO, m[1]);
  if (!file || !fs.existsSync(file)) return route.fulfill({ status: 404, body: "no" });
  route.fulfill({ status: 200, body: fs.readFileSync(file), headers: {
    "Access-Control-Allow-Origin": "*",
    "Content-Type": m[2] === "css" ? "text/css" : "text/javascript" } });
}

// Harness only. While the shell carries no pin its tags hold __PIN_ tokens and publish inlines
// the assets, so no CDN request would ever be made. This fills the tokens in the temp copy with
// a made-up commit and the hash of the working-tree files, which makes publish leave CDN tags
// and lets the browser run the same path a pinned shell takes. A shell that already carries a
// pin has no token left, so nothing changes.
function pinForHarness(work, p) {
  const tp = path.join(work, "dashboard_template.html");
  let tpl = fs.readFileSync(tp, "utf8");
  if (!tpl.includes("__PIN_")) return;
  const sri = f => "sha384-" + crypto.createHash("sha384")
    .update(fs.readFileSync(path.join(REPO, p.dir, f))).digest("base64");
  tpl = tpl.split("__PIN_SHA__").join("0".repeat(40))
           .split("__PIN_CSS_SRI__").join(sri("dashboard.css"))
           .split("__PIN_JS_SRI__").join(sri("dashboard.js"));
  fs.writeFileSync(tp, tpl);
}

// ---- fixtures: enough items that the page is several viewports tall ---------------------
function fixtures(tmp) {
  const wide = n => ({
    head: "Ties to the cent against the signed support, and the split reconciles.",
    facts: ["Line one of the arithmetic for item " + n + ".",
            "Line two, naming the counterparty and the subsidiary.",
            "Line three, on fees and tax at order stage."],
    detail: "Detail line for item " + n + ".", verdict: n % 7 === 0 ? "flagged" : "clear",
  });
  const pc = {}, ns = {};
  for (let n = 0; n < 22; n++) pc["i" + n] = Object.assign({
    itemId: String(1000 + n), wfId: String(9000 + n), projectId: "9", commitmentId: "8",
    kind: "cco", type: "Purchase Order", docNo: "PO17" + String(n).padStart(3, "0"),
    project: "CAMPUS - Building " + (n % 5 + 1), counterparty: "Counterparty " + n,
    amount: 10000 + n * 137, step: "Review", dueDate: "9/" + (n % 28 + 1) + "/2026",
    responses: ["Approve", "With notes", "Reject"], supportRead: ["support.pdf"],
    poNote: "New commitment - this order is itself the commitment, no prior billings.",
  }, wide(n));
  for (let n = 0; n < 20; n++) ns[String(2500000 + n)] = Object.assign({
    type: "Bill", docNo: "B" + String(n).padStart(5, "0"), vendor: "Vendor " + n,
    amount: 20000 + n * 211, trandate: "8/" + (n % 28 + 1) + "/2026",
    attachmentFile: "support.pdf",
  }, wide(n));

  const serve = path.join(tmp, "serve");
  fs.mkdirSync(serve, { recursive: true });
  for (const p of PLUGINS) {
    const work = path.join(tmp, p.label);
    fs.mkdirSync(work, { recursive: true });
    for (const f of ["publish_dashboard.py", "dashboard_template.html", "dashboard.css", "dashboard.js"])
      fs.copyFileSync(path.join(REPO, p.dir, f), path.join(work, f));
    pinForHarness(work, p);
    // A built script carries its page in a section, so a shell the harness pinned goes in again.
    if (fs.readFileSync(path.join(work, "publish_dashboard.py"), "utf8").includes("#__BUILT:page__"))
      execFileSync("python3", [path.join(REPO, "scripts", "build_page.py"), work], { stdio: "pipe" });
    const items = p.label === "procore" ? pc : ns;
    const cfg = p.label === "procore" ? { company: "0", icrToolId: "0" }
                                      : { me: 42, account: "1", tool: "t" };
    fs.writeFileSync(path.join(work, p.log), JSON.stringify({
      lastCompletedRun: "2026-08-27", lastRunTime: "2026-08-27 13:25",
      suppressed: 10, config: cfg, items: items }));
    execFileSync("python3", [path.join(work, "publish_dashboard.py"),
                             path.join(serve, p.file)], { stdio: "pipe" });
  }
  // The onboarding sheet is the third screen. It is one self-contained file, so a copy serves.
  if (SHOTS) fs.copyFileSync(path.join(REPO, "docs", "onboarding.html"),
                             path.join(serve, "onboarding.html"));
  return serve;
}

// A host page that only does what the real one does: hold the widget in a scrolling column.
const HOST = `<!DOCTYPE html><html><head><meta charset="utf-8"><title>host</title>
<style>body{margin:0;font:14px sans-serif}#sc{height:100vh;overflow-y:auto;background:#e8e8e6}
.sp{padding:40px 20px}iframe{display:block;width:920px;border:0;margin:0 auto}</style></head>
<body><div id="sc"><div class="sp" style="height:320px">turn above</div>
<iframe id="w" scrolling="no" height="600"></iframe>
<div class="sp" style="height:700px">turn below</div></div>
<script>var q=new URLSearchParams(location.search),w=document.getElementById('w');
if(q.get('fixed')){w.setAttribute('scrolling','yes');w.setAttribute('height',760);
  document.getElementById('sc').style.height='auto'}
w.src='http://127.0.0.1:8092/'+q.get('d');</script></body></html>`;

function servers(serve) {
  const host = http.createServer((q, r) => { r.writeHead(200, { "Content-Type": "text/html; charset=utf-8" }); r.end(HOST); });
  const kid = http.createServer((q, r) => {
    const f = path.join(serve, path.basename(decodeURIComponent(q.url.split("?")[0])));
    if (!fs.existsSync(f)) { r.writeHead(404); return r.end("no"); }
    r.writeHead(200, { "Content-Type": "text/html; charset=utf-8" });
    r.end(fs.readFileSync(f));
  });
  host.listen(8091, "127.0.0.1");
  kid.listen(8092, "127.0.0.1");
  return () => { host.close(); kid.close(); };
}

async function suite(page, p) {
  console.log("\n=== " + p.label + " ===");
  await page.goto("http://127.0.0.1:8091/?d=" + p.file);
  await page.waitForTimeout(700);
  // Match on the origin, not the filename: the host's own URL carries the filename in its
  // query string and matching that picks the parent frame, which has no #floathdr in it.
  const fr = page.frames().find(f => f.url().startsWith("http://127.0.0.1:8092/"));
  if (!fr) return ck(p.label + ": widget frame loaded", false);

  // The page's own guard has to be quiet and the CDN tags, when the shell has them, have to
  // have passed their integrity check and run: __dashOK is the last line of dashboard.js.
  const code = await fr.evaluate(() => ({
    cdn: !!document.querySelector("script[data-dash]"), ok: window.__dashOK === true,
    banner: [...document.body.children].some(e => e.style.position === "sticky" && e.style.zIndex === "999") }));
  ck(p.label + ": dashboard code ran (" + (code.cdn ? "from the CDN tags" : "inlined") + ") and the guard is quiet",
     code.ok && !code.banner, JSON.stringify(code));

  // The host sizes the frame to the widget's content. That is what removes its scrollport.
  const ch = await fr.evaluate(() => document.documentElement.scrollHeight);
  await page.evaluate(h => document.getElementById("w").setAttribute("height", h), ch);
  await page.waitForTimeout(500);

  const inner = await fr.evaluate(() => ({ ih: innerHeight, sh: document.documentElement.scrollHeight, sy: scrollY }));
  ck("the frame has no scrollport of its own", inner.ih === inner.sh && inner.sy === 0, JSON.stringify(inner));
  ck("the page is several viewports tall (" + ch + "px vs " + VH + ")", ch > VH * 2);

  const sc = y => page.evaluate(o => document.getElementById("sc").scrollTop = o, y);
  const disp = () => fr.evaluate(() => getComputedStyle(document.getElementById("floathdr")).display);
  const box = async s => { const h = await fr.$(s); return h ? await h.boundingBox() : null; };

  await sc(0); await page.waitForTimeout(300);
  ck("no floating bar while the real header is on screen", (await disp()) === "none");
  const tiles = await fr.evaluate(() => document.querySelectorAll("#bandsen i").length);
  ck("sentinel tiled to the whole page (" + tiles + " tiles)", tiles >= Math.floor(ch / 100));

  let worst = -1; const spots = new Set();
  for (const y of [1200, 1900, 2600, 3400, 4100]) {
    await sc(y); await page.waitForTimeout(320);
    const b = await box("#floathdr .floatbar");
    if ((await disp()) === "none" || !b) { ck("host at " + y + ": bar is shown", false); continue; }
    spots.add(Math.round(b.y * 100) / 100 + "@" + y);
    worst = Math.max(worst, b.y);
    ck("host at " + y + ": bar fully on screen at viewport y=" + Math.round(b.y),
       b.y >= -1 && b.y + b.height <= VH + 1, "y=" + b.y.toFixed(1) + " h=" + b.height.toFixed(0));
  }
  ck("the bar tracked every offset rather than sticking at one", spots.size >= 4, spots.size + " of 5");
  ck("the bar rides the top edge (worst y=" + worst.toFixed(0) + ")", worst >= 0 && worst < 40);

  await sc(3400); await page.waitForTimeout(300);
  await (await fr.$("#floathdr button")).click();
  await page.waitForTimeout(500);
  const tb = await box(".toolbar");
  ck("Filters ↑ scrolls the host back to the real toolbar", !!tb && tb.y >= -1 && tb.y < VH,
     "toolbar y=" + (tb ? tb.y.toFixed(0) : "off screen"));
  ck("and the bar stands down once the real header is back", (await disp()) === "none");

  // retired: see branch archive/actionable-retired, actionable-retired/scripts/measure_float.cut.js, review-only-mode
  await fr.evaluate(() => { try { localStorage.clear(); } catch (e) {} });
}

// The other host arrangement: a frame with a scrollport of its own, which is what the
// 2026-08-26 report says this host is NOT - but the report is a report, and the band maths
// has to hold either way or the feature rests on it. It does hold, because intersectionRect
// and .wrap's own rect are read in the same client coordinate space, so subtracting one from
// the other gives the right offset whichever side did the scrolling.
async function suiteInternalScroll(page, p) {
  console.log("\n=== " + p.label + ", frame scrolling itself ===");
  await page.goto("http://127.0.0.1:8091/?d=" + p.file + "&fixed=1");
  await page.waitForTimeout(700);
  const fr = page.frames().find(f => f.url().startsWith("http://127.0.0.1:8092/"));
  const inner = await fr.evaluate(() => ({ ih: innerHeight, sh: document.documentElement.scrollHeight }));
  ck("the frame does have its own scrollport here", inner.ih < inner.sh, JSON.stringify(inner));
  for (const y of [900, 1800, 3000]) {
    await fr.evaluate(o => window.scrollTo(0, o), y);
    await page.waitForTimeout(350);
    const h = await fr.$("#floathdr .floatbar");
    const b = h ? await h.boundingBox() : null;
    ck("frame scrolled to " + y + ": bar on screen at y=" + (b ? Math.round(b.y) : "-"),
       !!b && b.y >= -1 && b.y + b.height <= VH + 1);
  }
}

// ---- device usability captures ----------------------------------------------------------
// D81, device usability check, asks for every screen at three widths and in both themes. A
// screenshot is not a measurement, so every capture also reports scrollWidth against the
// viewport width. A horizontal overflow at 390px is then a number in summary.txt and not a
// judgement. The images stay for a person to read, because a metric is not appearance.
// Every screen is captured on its own and not inside the host frame. The reader's device sizes
// the screen. The host frame is a fixed 920px wide and would hide the narrow case.
const SHOT_PAGES = [
  { name: "procore", file: "pc.html" },
  { name: "netsuite", file: "ns.html" },
  { name: "onboarding", file: "onboarding.html" },
];

async function captures(browser, dir) {
  console.log("\n=== device usability captures ===");
  fs.mkdirSync(dir, { recursive: true });
  const rows = [];
  for (const p of SHOT_PAGES) {
    for (const width of SHOT_WIDTHS) {
      for (const scheme of SHOT_SCHEMES) {
        const file = p.name + "-" + width + "-" + scheme + ".png";
        const shot = await browser.newPage({ viewport: { width: width, height: VH } });
        const errs = [];
        shot.on("pageerror", e => errs.push(e.message));
        await shot.route("https://cdn.jsdelivr.net/**", routeCdn);
        try {
          await shot.emulateMedia({ colorScheme: scheme });
          await shot.goto("http://127.0.0.1:8092/" + p.file);
          await shot.waitForTimeout(600);
          const m = await shot.evaluate(() => ({
            sw: document.documentElement.scrollWidth,
            sh: document.documentElement.scrollHeight,
          }));
          await shot.screenshot({ path: path.join(dir, file), fullPage: true });
          rows.push({ file: file, page: p.name, width: width, scheme: scheme,
                      sw: m.sw, sh: m.sh, over: m.sw - width });
          console.log("  shot  " + file + "   [scrollWidth " + m.sw + " vs viewport " + width +
                      ", overflow " + (m.sw - width) + ", height " + m.sh + "]");
          if (errs.length) ck(file + ": no page error", false, errs.join(" | "));
        } finally { await shot.close(); }
      }
    }
  }
  const pad = (v, n) => String(v).padEnd(n);
  const lines = [
    "device usability captures",
    "generated: " + new Date().toISOString(),
    "widths: " + SHOT_WIDTHS.join("px, ") + "px. schemes: " + SHOT_SCHEMES.join(", ") + ".",
    "scrollWidth is document.documentElement.scrollWidth after load.",
    "overflow is scrollWidth minus the viewport width. Above 0 means a horizontal scrollbar.",
    "the dashboard float header is position:sticky. A full-page capture paints it once, over",
    "the rows near the bottom edge of the first viewport. That overlap is a capture artefact.",
    "",
    pad("file", 30) + pad("page", 12) + pad("viewport", 10) + pad("scheme", 8) +
      pad("scrollWidth", 13) + pad("overflow", 10) + "scrollHeight",
  ];
  for (const r of rows)
    lines.push(pad(r.file, 30) + pad(r.page, 12) + pad(r.width, 10) + pad(r.scheme, 8) +
               pad(r.sw, 13) + pad(r.over, 10) + r.sh);
  const over = rows.filter(r => r.over > 0);
  lines.push("");
  lines.push("captures: " + rows.length + ". captures with overflow: " + over.length + ".");
  for (const r of over) lines.push("overflow: " + r.file + " by " + r.over + "px.");
  fs.writeFileSync(path.join(dir, "summary.txt"), lines.join("\n") + "\n");
  console.log("  " + rows.length + " captures and summary.txt in " + path.relative(REPO, dir));
  console.log("  captures with a horizontal overflow: " + over.length);
}

(async () => {
  let chromium;
  try { ({ chromium } = require("playwright")); }
  catch (e) { console.error("needs playwright: NODE_PATH=$(npm root -g) node scripts/measure_float.js"); process.exit(2); }
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "floatmeasure-"));
  const stop = servers(fixtures(tmp));
  const opts = { args: ["--no-sandbox"] };
  if (process.env.CHROME_PATH) opts.executablePath = process.env.CHROME_PATH;
  const browser = await chromium.launch(opts);
  const page = await browser.newPage({ viewport: { width: 1000, height: VH } });
  page.on("pageerror", e => { console.log("  PAGE ERROR: " + e.message); fails++; });
  await page.route("https://cdn.jsdelivr.net/**", routeCdn);
  try {
    for (const p of PLUGINS) await suite(page, p);
    await suiteInternalScroll(page, PLUGINS[0]);
    if (SHOTS) await captures(browser, SHOTS);
  }
  finally {
    await browser.close(); stop();
    fs.rmSync(tmp, { recursive: true, force: true });
  }
  console.log("\n" + (fails ? fails + " FAILURE(S)" : "all measurements passed"));
  process.exit(fails ? 1 : 0);
})().catch(e => { console.error("ERR", e); process.exit(1); });
