// Vegan menü düğmesi testi: ana ekran kartı ve Yemek Takvimi arasında ortak seçim, cihazda hatırlama, vegan verisi yokken düğmenin çıkmaması.
// yemek.js tek başına, küçük bir sayfada ve uydurma menüyle çalıştırılır (öğrenci verisi gerekmez).
// Kullanım: node test/vegan.mjs [--ekran <klasör>]
import { createRequire } from "node:module";
import { readFileSync } from "node:fs";
import assert from "node:assert/strict";
const { chromium } = createRequire(import.meta.url)("playwright");
const i = process.argv.indexOf("--ekran"), ekran = i > 0 ? process.argv[i + 1] : null;
const oku = f => readFileSync(new URL("../" + f, import.meta.url), "utf8");
const html = `<!doctype html><html lang="tr"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<style>:root{--accent:#0b7a4b;--accent-soft:#e3f3ea;--line:#d8dfda;--bg:#f5f7f5;--surface:#fff;--ink:#17211b;--muted:#5f6b64;--pdo:#c77700;--display:sans-serif;--body:sans-serif}
body{margin:16px;font-family:sans-serif;background:var(--bg);color:var(--ink)}.card,.hm-card{background:var(--surface);border:1px solid var(--line);border-radius:16px}
body[data-route="yemek"] #kart{display:none}</style><link rel="stylesheet" href="/yemek.css">
<body data-route="ana"><div id="kart" style="width:164px"></div><div id="yemekView"></div><script src="/yemek.js"></script>
<script>const ciz=()=>{document.getElementById("kart").innerHTML=YemekUI.homeCard("2026-12-30",false)};addEventListener("hm-yemek-data",ciz);ciz()</script></body></html>`;
const veri = vegan => JSON.stringify({ schemaVersion: 1, source: [], dates: [
  { date: "2026-12-30", meals: { breakfast: { items: ["Pizza"] }, lunch: { items: ["Dana Güveç"] }, dinner: { items: ["Dana Güveç"] }, ...(vegan ? { vegan: { items: ["Domates Çorbası", "Zeytinyağlı Enginar"] } } : {}) } },
  { date: "2026-12-31", meals: { breakfast: null, lunch: { items: ["Piliç Şinitzel"] }, dinner: null } }] });
const b = await chromium.launch();
async function ac(vegan) {
  const ctx = await b.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, locale: "tr-TR", timezoneId: "Europe/Istanbul" });
  const page = await ctx.newPage(); page.on("pageerror", e => { throw e; });
  await page.clock.setFixedTime(new Date("2026-12-30T10:00:00+03:00"));
  await ctx.route("**/*", r => { const p = new URL(r.request().url()).pathname;
    return p === "/" ? r.fulfill({ contentType: "text/html", body: html }) : p === "/yemek.json" ? r.fulfill({ contentType: "application/json", body: veri(vegan) })
      : ["/yemek.js", "/yemek.css"].includes(p) ? r.fulfill({ contentType: p.endsWith("css") ? "text/css" : "text/javascript", body: oku(p.slice(1)) }) : r.fulfill({ status: 404, body: "" }); });
  await page.goto("http://hemsefer.test/"); await page.waitForSelector(".hm-lunch-list"); return page;
}
const git = (p, r) => p.evaluate(r => { document.body.dataset.route = r; dispatchEvent(new Event("hm-route")); }, r);
const cek = (p, ad) => ekran ? p.screenshot({ path: `${ekran}/${ad}.png` }) : null;
const kart = p => p.locator(".hm-lunch-list").innerText(), dugme = (p, k) => p.locator(k + " [data-yemek-vegan]");
let p = await ac(true);
assert.match(await kart(p), /Dana Güveç/); assert.equal(await dugme(p, "#kart").getAttribute("aria-pressed"), "false"); assert.match(await p.locator(".hm-lunch-title").innerText(), /öğle|ÖĞLE/); await cek(p, "kart-normal");
await dugme(p, "#kart").click();
assert.match(await kart(p), /Enginar/); assert.equal(await dugme(p, "#kart").getAttribute("aria-pressed"), "true"); assert.equal(await p.evaluate(() => location.hash), "", "Vegan düğmesi takvimi açmamalı");
assert.ok(await p.evaluate(() => { const k = document.querySelector(".hm-lunch"); return k.scrollWidth <= k.clientWidth && k.querySelector("[data-yemek-vegan]").getBoundingClientRect().width <= 130; }), "dar karta sığmıyor"); await cek(p, "kart-vegan");
await p.reload(); await p.waitForSelector(".hm-lunch-list"); assert.match(await kart(p), /Enginar/, "yenileyince hatırlanmadı");
await git(p, "yemek"); const takvim = v => p.locator(`#yemekView [data-yemek-vegan="${v}"]`), ogunler = () => p.locator(".ym-meals").innerText();
assert.match(await ogunler(), /Enginar/); assert.equal(await p.locator(".ym-hgun").count(), 7); assert.equal(await p.locator(".ym-hgun.has-data").count(), 1); await cek(p, "takvim-vegan");
await p.locator('[data-ym-day="2026-12-31"]').click(); assert.match(await ogunler(), /bilgi bulunmuyor/);
await takvim(0).click(); assert.match(await ogunler(), /Şinitzel/); await cek(p, "takvim-normal");
await takvim(0).click(); assert.match(await ogunler(), /Şinitzel/, "seçili düğmeye yeniden basınca değişmemeli");
// hafta ay sınırını aşar; "Bütün ay" açılır, gün seçince ay görünümü kalır ve hatırlanır
await p.locator('[data-ym-day="2027-01-01"]').click(); assert.match(await p.locator(".ym-haftabar h3").innerText(), /Ocak 2027/i);
await p.locator("[data-ym-ay]").click(); assert.equal(await p.locator(".ym-day").count(), 31); await p.locator('[data-ym-month="-1"]').click(); 
await p.locator('[data-ym-month="-1"]').click(); await p.locator("[data-ym-bugun]").click();   // aylık görünümde Bugün
assert.equal(await p.locator('.ym-day[aria-pressed="true"]').getAttribute("data-ym-day"), "2026-12-30"); assert.match(await p.locator(".ym-haftabar h3").innerText(), /Aralık 2026/i); assert.ok(await p.locator("[data-ym-bugun]").isDisabled());
await cek(p, "takvim-ay");
await p.locator('[data-ym-day="2026-12-30"]').click(); assert.equal(await p.locator(".ym-day").count(), 31); assert.match(await ogunler(), /Dana Güveç/);
await p.reload(); await p.waitForSelector(".hm-lunch-list"); await git(p, "yemek"); assert.equal(await p.locator(".ym-hgun").count(), 0, "ay görünümü hatırlanmadı");
await p.locator("[data-ym-ay]").click(); await p.reload(); await p.waitForSelector(".hm-lunch-list"); await git(p, "yemek"); assert.equal(await p.locator(".ym-hgun").count(), 7, "hafta görünümü hatırlanmadı");
// yeniden yükleme seçili günü bugüne alır; karta yansıma kontrolü için gün yeniden seçilir
await p.locator("[data-ym-ay]").click();
if (/Ocak/i.test(await p.locator(".ym-haftabar h3").innerText())) await p.locator('[data-ym-month="-1"]').click();
await p.locator('[data-ym-day="2026-12-30"]').click();
await git(p, "ana"); assert.match(await kart(p), /Dana Güveç/, "takvimdeki seçim karta yansımadı");
p = await ac(false); await p.evaluate(() => localStorage.setItem("yemek_vegan", "1")); await p.reload(); await p.waitForSelector(".hm-lunch-list");
assert.match(await kart(p), /Dana Güveç/); assert.equal(await p.locator("[data-yemek-vegan]").count(), 0);
// kartın herhangi bir yerine (yemek adına) dokunmak Yemek Takvimi'ni açar
{ const k = await p.locator(".hm-lunch-list li").first().boundingBox(); await p.mouse.click(k.x + 5, k.y + 5); assert.equal(await p.evaluate(() => location.hash), "#yemek", "karta dokununca takvim açılmadı"); }
await b.close(); console.log("vegan: tüm kontroller geçti");
