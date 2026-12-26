// Ezan Vakti testi: ana ekran kartı ve sekme, günün ve yılın farklı anlarında doğru vakti ve geri sayımı gösteriyor mu?
//
// Kullanım: node test/ezan.mjs [--site <klasör>] [--resim <klasör>]   (--resim: telefon görüntülerini de kaydeder)
//
// Vakitler test için uydurulur (gerçek ezan.json yıldan yıla değişir); beklenen değerler elle yazılmıştır.
import { createRequire } from "node:module";
import { createServer } from "node:http";
import { readFileSync, writeFileSync, existsSync, mkdtempSync, cpSync, rmSync, mkdirSync } from "node:fs";
import { join, extname } from "node:path";
import { tmpdir } from "node:os";
import { pbkdf2Sync } from "node:crypto";
const { chromium } = createRequire(import.meta.url)("playwright");

const arg = (k, v) => { const i = process.argv.indexOf("--" + k); return i > 0 ? process.argv[i + 1] : v; };
const SITE = arg("site", "."), RESIM = arg("resim", null);
if (RESIM) mkdirSync(RESIM, { recursive: true });
const dir = mkdtempSync(join(tmpdir(), "hs-ezan-"));
for (const f of ["index.html", "data.json", "desc.json", "manifest.json", "icon.svg", "yemek.json", "yemek.css", "yemek.js", "ezan.css", "ezan.js", "canli.js", "kampus.json",
  ...["2", "3", "4", "5", "6"].map(n => `d${n}.json`), ...["1", "2", "3", "4", "5", "6"].map(n => `i${n}.json`)])
  if (existsSync(join(SITE, f))) cpSync(join(SITE, f), join(dir, f));

// 20 Aralık 2026 – 31 Aralık 2027: sabit vakitler; 1 Ramazan 1448 = 8 Şubat 2027 (29 gün)
const ekle = (d, n) => new Date(Date.parse(d + "T12:00:00Z") + n * 864e5).toISOString().slice(0, 10);
const gunler = {};
for (let d = "2026-12-20", i = -50; d <= "2027-12-31"; d = ekle(d, 1), i++)
  gunler[d] = ["06:30", "08:00", "13:15", "16:00", "18:30", "19:50", i < 0 ? "5 Şaban 1448" : i < 29 ? `${i + 1} Ramazan 1448` : i < 58 ? `${i - 28} Şevval 1448` : "5 Zilkade 1448"];
writeFileSync(join(dir, "ezan.json"), RESIM ? readFileSync(join(SITE, "ezan.json")) : JSON.stringify({ surum: 1, gunler }));

const ogr = JSON.parse(readFileSync(join(SITE, "ogr.json"), "utf8"));
const kdf = { salt: ogr.kdf.salt, iter: 1000 }, sk = {}, no = {};
for (const r of Object.values(ogr.sk)) for (const [k, rec] of Object.entries(r)) {
  if (no[k] || !["1", "6"].includes(k)) continue;
  no[k] = String(9900000000 + +k);
  sk[pbkdf2Sync(no[k], Buffer.from(kdf.salt, "hex"), kdf.iter, 32, "sha256").toString("hex").slice(0, 24)] = { [k]: rec };
}
writeFileSync(join(dir, "ogr.json"), JSON.stringify({ v: 1, kdf, sk }));
const d1 = JSON.parse(readFileSync(join(SITE, "data.json"), "utf8")); d1.kdf = kdf; d1.sk = {};
writeFileSync(join(dir, "data.json"), JSON.stringify(d1));

const TUR = { ".html": "text/html; charset=utf-8", ".json": "application/json", ".js": "text/javascript", ".css": "text/css", ".svg": "image/svg+xml" };
const srv = createServer((q, r) => {
  const p = decodeURIComponent(new URL(q.url, "http://x").pathname), f = join(dir, p === "/" ? "index.html" : p);
  if (!f.startsWith(dir) || !existsSync(f)) { r.writeHead(404); return r.end(); }
  r.writeHead(200, { "content-type": TUR[extname(f)] || "application/octet-stream" }); r.end(readFileSync(f));
});
await new Promise(ok => srv.listen(0, "127.0.0.1", ok));
const URL_ = `http://127.0.0.1:${srv.address().port}/`;
const hatalar = []; let kontrol = 0;
const esit = (ad, bulunan, beklenen) => { kontrol++; if (bulunan !== beklenen) hatalar.push({ ad, bulunan, beklenen }); };

const browser = await chromium.launch();
async function ac(d, s, { hash = "", donem = "1", tz = "Europe/Istanbul", en = 390, koyu = false, bozuk = false } = {}) {
  const ctx = await browser.newContext({ timezoneId: tz, locale: "tr-TR", viewport: { width: en, height: 844 }, deviceScaleFactor: RESIM ? 2 : 1, colorScheme: koyu ? "dark" : "light" });
  await ctx.route(u => !String(u).startsWith(URL_) && !(RESIM && /fonts\.g/.test(String(u))), r => r.abort());
  if (bozuk) await ctx.route(/ezan\.json/, r => r.abort());
  const page = await ctx.newPage();
  page.on("pageerror", e => hatalar.push({ ad: `${d} ${s}`, sayfaHatasi: String(e.message || e) }));
  await page.clock.install({ time: new Date(`${d}T${s}+03:00`) });
  await page.addInitScript(no => { try { for (const [k, v] of [["yasalOkundu2", "1"], ["haber_yemek_sayi", "9"], ["haber_d6_sayi", "9"], ["haber_tanitim_sayi", "9"], ["onay2_" + no, "2026-12-01T00:00:00Z"], ["ogrNo", no]]) localStorage.setItem(k, v); } catch (e) {} }, no[donem]);
  await page.goto(URL_ + hash);
  await page.waitForFunction(() => document.querySelector(".hm-ezan") && document.querySelector(".hm-lunch"), null, { timeout: 30000 });
  await page.waitForTimeout(300);
  return { ctx, page };
}
const oku = (page, sec) => page.evaluate(s => (document.querySelector(s)?.textContent || "").replace(/\s+/g, " ").trim(), sec);

if (RESIM) {
  for (const [ad, d, s, o] of [["ana", "2026-12-28", "14:16:30", {}], ["ana-koyu", "2026-12-28", "14:16:30", { koyu: true }], ["ana-360", "2026-12-28", "20:30:00", { en: 360 }],
    ["ana-d6", "2026-12-28", "14:16:30", { donem: "6" }], ["sekme", "2026-12-28", "14:16:30", { hash: "#ezan" }], ["sekme-koyu", "2026-12-28", "14:16:30", { hash: "#ezan", koyu: true }],
    ["sekme-360", "2026-12-28", "20:30:00", { hash: "#ezan", en: 360 }], ["ramazan", "2027-02-12", "17:05:00", { hash: "#ezan" }], ["ramazan-ana", "2027-02-12", "17:05:00", {}], ["ana-kerahat", "2026-12-28", "08:50:00", {}], ["ana-kerahat-360", "2026-12-28", "16:53:00", { en: 360, koyu: true }], ["kerahat", "2026-12-28", "08:50:00", { hash: "#ezan", en: 360, koyu: true }], ["kerahat-yaz", "2027-06-21", "20:10:00", { hash: "#ezan" }], ["genis", "2026-12-28", "14:16:30", { hash: "#ezan", en: 1100 }]]) {
    const { ctx, page } = await ac(d, s, o);
    if (ad.startsWith("kerahat")) await page.locator(".ez-yay").locator("..").screenshot({ path: join(RESIM, ad + "-kart.png") });
    if (!o.hash) await page.evaluate(() => { document.querySelector(".hm-ikili").scrollIntoView({ block: "center" }); });
    await page.waitForTimeout(400);
    await page.screenshot({ path: join(RESIM, ad + ".png"), fullPage: !!o.hash, animations: "disabled" });
    const tas = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth); if (tas > 0) hatalar.push({ ad, tasma: tas });
    if (ad === "ana") { await page.click("#moreBtn"); await page.clock.runFor(600); await page.waitForTimeout(500); await page.screenshot({ path: join(RESIM, "menu.png") }); }
    await ctx.close();
  }
} else {
  // kart: vakit, saat, kalan
  for (const [d, s, bek, o] of [
    ["2026-12-28", "14:16:30", "İkindi16:001 sa 44 dk kaldı"], ["2026-12-28", "15:59:59", "İkindi16:001 dk kaldı"], ["2026-12-28", "16:00:00", "Akşam18:302 sa 30 dk kaldı"],
    ["2026-12-28", "03:00:00", "İmsak06:303 sa 30 dk kaldı"], ["2026-12-28", "19:50:00", "İmsak yarın06:3010 sa 40 dk kaldı"],
    ["2026-12-28", "14:16:30", "İkindi16:001 sa 44 dk kaldı", { tz: "America/New_York" }], ["2026-12-28", "14:16:30", "İkindi16:001 sa 44 dk kaldı", { donem: "6" }],
    ["2027-02-12", "17:00:00", "Akşam iftar18:301 sa 30 dk kaldı"], ["2027-02-07", "21:00:00", "İmsak sahur biter06:309 sa 30 dk kaldı"], ["2027-03-08", "21:00:00", "İmsak yarın06:309 sa 30 dk kaldı"]]) {
    const { ctx, page } = await ac(d, s, o); await page.clock.setFixedTime(new Date(`${d}T${s}+03:00`)); await page.clock.runFor(1100);
    esit(`kart ${d} ${s} ${JSON.stringify(o || {})}`, await oku(page, ".ez-kart"), bek);
    esit("sıra: yemek solda, ezan sağda", await page.evaluate(() => { const [a, b] = [".hm-lunch", ".hm-ezan"].map(s => document.querySelector(s).getBoundingClientRect()); return a.right <= b.left && Math.abs(a.top - b.top) < 1; }), true);
    await ctx.close();
  }
  // karttaki kerahat notu: yalnız kerahat vaktinde
  for (const [s, bek] of [["07:59:59", ""], ["08:50:00", "Kerahat vakti · 28 dk"], ["09:18:00", ""], ["13:04:59", ""], ["13:05:00", "Kerahat vakti · 10 dk"], ["14:16:00", ""], ["17:10:00", "Kerahat vakti · 1 sa 20 dk"], ["18:30:00", ""]]) {
    const { ctx, page } = await ac("2026-12-26", s); await page.clock.setFixedTime(new Date(`2026-12-26T${s}+03:00`)); await page.clock.runFor(1100);
    esit(`kartta kerahat ${s}`, await oku(page, ".hm-ezan .ez-kerahat"), bek); await ctx.close();
  }
  // Ramazan kutusu ve yayın içindeki geri sayım
  for (const [d, s, bek, yay] of [["2026-12-26", "12:00:00", "44 günRamazan’a kaldıİlk oruç 8 Şubat 2027 Pazartesi", "Öğle 13:1501:15:00 kaldı"], ["2027-02-07", "23:00:00", "1 günRamazan’a kaldı", "İmsak 06:30sahurun bitmesine 07:30:00"],
    ["2027-02-08", "05:30:00", "1. günRamazan · imsak 06:30 · iftar 18:30", "İmsak 06:30sahurun bitmesine 01:00:00"], ["2027-02-08", "18:00:00", "1. günRamazan", "Akşam 18:30iftara 00:30:00"],
    ["2027-02-08", "20:00:00", "1. günRamazan", "İmsak 06:30sahurun bitmesine 10:30:00"], ["2027-03-08", "18:30:00", "YarınRamazan Bayramı9 Mart 2027 Salı", "Yatsı 19:5001:20:00 kaldı"],
    ["2027-03-08", "21:00:00", "YarınRamazan Bayramı", "İmsak 06:30yarın · 09:30:00 kaldı"], ["2027-03-09", "10:00:00", "325 günBugün Ramazan Bayramı’nın 1. günüGelecek Ramazan’a yaklaşıkTahminî başlangıç 28 Ocak 2028", "Öğle 13:1503:15:00 kaldı"]]) {
    const { ctx, page } = await ac(d, s, { hash: "#ezan" }); await page.clock.setFixedTime(new Date(`${d}T${s}+03:00`)); await page.clock.runFor(1100);
    esit(`Ramazan ${d} ${s}`, (await oku(page, ".ez-ramazan")).slice(0, bek.length), bek);
    esit(`yay ${d} ${s}`, (await oku(page, ".ez-orta")).replace("Sıradaki vakit: ", ""), yay); await ctx.close();
  }
  // küçük telefonda (üst başlık dahil 674 px görünür alan) güneş, vakitler ve Ramazan kaydırmadan görünür
  for (const en of [360, 320]) {
    const { ctx, page } = await ac("2026-12-28", "17:10:00", { hash: "#ezan", en });
    esit(`ilk ekran ${en}`, await page.evaluate(() => document.querySelector(".ez-ramazan").getBoundingClientRect().bottom + scrollY <= 674), true);
    esit(`taşma ${en}`, await page.evaluate(() => document.documentElement.scrollWidth - innerWidth), 0); await ctx.close();
  }
  { // karttan sekmeye, tablo, gün dönümü
    const { ctx, page } = await ac("2026-12-28", "23:59:30"); await page.click("[data-ezan-go]");
    await page.waitForFunction(() => document.body.dataset.route === "ezan");
    esit("başlık", await page.title(), "Ezan Vakti · Hemsefer");
    esit("7 gün", await page.locator(".ez-tablo tbody tr").count(), 7); await page.click("[data-ezan-hepsi]"); esit("30 gün", await page.locator(".ez-tablo tbody tr").count(), 30);
    esit("gece yarısından önce", /28 Aralık 2026/.test(await oku(page, "#ezanView header p")), true); await page.clock.runFor(40000);
    esit("gece yarısından sonra", /29 Aralık 2026/.test(await oku(page, "#ezanView header p")), true); await ctx.close();
  }
  { const { ctx, page } = await ac("2026-12-28", "12:00:00", { bozuk: true });
    esit("veri yoksa kart", await oku(page, ".ez-kart"), "–Ezan vakitleri şu anda yüklenemiyor."); await ctx.close(); }
  // kerahat: uydurma vakitlerde Güneş 08:00, Öğle 13:15, Akşam 18:30; 26 Aralık'ta gerçek doğuş 08:28, batış 17:41 → 08:00–09:18, 13:05–13:15, 16:51–18:30
  for (const [s, bek] of [["07:59:59", "Kerahat değil · sıradaki 08:00"], ["08:00:00", "Şu an kerahat vakti · 1 sa 18 dk sonra bitiyor"], ["09:17:30", "Şu an kerahat vakti · 1 dk sonra bitiyor"],
    ["09:18:00", "Kerahat değil · sıradaki 13:05"], ["13:05:00", "Şu an kerahat vakti · 10 dk sonra bitiyor"], ["13:15:00", "Kerahat değil · sıradaki 16:51"],
    ["18:29:59", "Şu an kerahat vakti · 1 dk sonra bitiyor"], ["18:30:00", "Kerahat değil · sıradaki yarın 08:00"]]) {
    const { ctx, page } = await ac("2026-12-26", s, { hash: "#ezan" }); await page.clock.setFixedTime(new Date(`2026-12-26T${s}+03:00`)); await page.clock.runFor(1100);
    esit(`kerahat ${s}`, await oku(page, ".ez-durum"), bek);
    esit("kerahat saatleri", await page.evaluate(() => [...document.querySelectorAll(".ez-yay text")].map(x => x.textContent).join(" ")), "08:00–09:18 13:05–13:15 16:51–18:30"); await ctx.close();
  }
  { const { ctx, page } = await ac("2026-12-26", "12:00:00", { hash: "#ezan" });   // Diyanet'in 26 Aralık 2026 için yazdığı astronomik saatler
    esit("gün doğumu ve batımı", await oku(page, ".ez-uclar"), "Doğuş 08:28Gündüz 9 sa 13 dkBatış 17:41"); await ctx.close(); }
}
await browser.close(); srv.close(); rmSync(dir, { recursive: true, force: true });
console.log(JSON.stringify({ kontrol, hata: hatalar.length }));
for (const h of hatalar.slice(0, 20)) console.log(JSON.stringify(h));
process.exit(hatalar.length ? 1 : 0);
