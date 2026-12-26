// Ana ekranın kaydırma yeri testi: başka sayfadan dönünce ana ekran kalınan yerden mi açılıyor; site yeni açılınca,
// ana ekrandayken "Ana ekran"a basınca baştan mı başlıyor; öteki sayfalar baştan mı açılıyor?
//
// Kullanım: node test/kaydirma.mjs [--site <klasör>]
import { createRequire } from "node:module";
import { createServer } from "node:http";
import { readFileSync, writeFileSync, existsSync, mkdtempSync, cpSync, rmSync } from "node:fs";
import { join, extname } from "node:path";
import { tmpdir } from "node:os";
import { pbkdf2Sync } from "node:crypto";
const { chromium } = createRequire(import.meta.url)("playwright");

const arg = (k, v) => { const i = process.argv.indexOf("--" + k); return i > 0 ? process.argv[i + 1] : v; };
const SITE = arg("site", ".");
const dir = mkdtempSync(join(tmpdir(), "hs-aksam-"));
for (const f of ["data.json", "desc.json", "manifest.json", "yemek.css", "yemek.js", "ezan.json", "ezan.css", "ezan.js", "canli.js", "kampus.json",
  ...["2", "3", "4", "5", "6"].map(n => `d${n}.json`), ...["1", "2", "3", "4", "5", "6"].map(n => `i${n}.json`)])
  if (existsSync(join(SITE, f))) cpSync(join(SITE, f), join(dir, f));
cpSync(join(SITE, "index.html"), join(dir, "index.html"));

const ogun = t => ({ breakfast: null, lunch: { items: [t] }, dinner: null });
writeFileSync(join(dir, "yemek.json"), JSON.stringify({ schemaVersion: 1, updatedAt: "2026-12-22", source: [],
  dates: ["2026-12-22", "2026-12-23"].map(date => ({ date, meals: ogun("Menü " + date) })) }));

const ogr = JSON.parse(readFileSync(join(SITE, "ogr.json"), "utf8"));
const kdf = { salt: ogr.kdf.salt, iter: 1000 }, sk = {}, liste = [], gorulen = new Set();
for (const r of Object.values(ogr.sk)) for (const [k, rec] of Object.entries(r)){
  if (gorulen.has(k)) continue; gorulen.add(k);
  const no = String(9900000000 + gorulen.size);
  sk[pbkdf2Sync(no, Buffer.from(kdf.salt, "hex"), kdf.iter, 32, "sha256").toString("hex").slice(0, 24)] = { [k]: rec };
  liste.push({ k, no });
}
writeFileSync(join(dir, "ogr.json"), JSON.stringify({ v: 1, kdf, sk }));
const d1 = JSON.parse(readFileSync(join(SITE, "data.json"), "utf8")); d1.kdf = kdf; d1.sk = {};
writeFileSync(join(dir, "data.json"), JSON.stringify(d1));

const TUR = { ".html": "text/html; charset=utf-8", ".json": "application/json", ".js": "text/javascript", ".css": "text/css" };
const srv = createServer((q, r) => {
  const p = decodeURIComponent(new URL(q.url, "http://x").pathname), f = join(dir, p === "/" ? "index.html" : p);
  if (!f.startsWith(dir) || !existsSync(f)) { r.writeHead(404); return r.end(); }
  r.writeHead(200, { "content-type": TUR[extname(f)] || "application/octet-stream" }); r.end(readFileSync(f));
});
await new Promise(ok => srv.listen(0, "127.0.0.1", ok));
const URL_ = `http://127.0.0.1:${srv.address().port}/`;

const hatalar = []; let kontrol = 0;
const bak = (ad, bulunan, beklenen) => { kontrol++; if (Math.abs(bulunan - beklenen) > 2) hatalar.push({ ad, bulunan, beklenen }); };
const browser = await chromium.launch(), x = liste.find(x => x.k === "2") || liste[0];

async function dene(ekran, viewport){
  const ctx = await browser.newContext({ timezoneId: "Europe/Istanbul", locale: "tr-TR", viewport });
  await ctx.route(u => !String(u).startsWith(URL_), r => r.abort());
  const page = await ctx.newPage();
  page.on("pageerror", e => hatalar.push({ ad: ekran, sayfaHatasi: String(e.message || e) }));
  await page.clock.install({ time: new Date("2026-12-22T10:00:00+03:00") });
  await page.addInitScript(no => { try { for (const [k, v] of [["yasalOkundu2", "1"], ["haber_yemek_sayi", "9"], ["haber_d6_sayi", "9"], ["haber_tanitim_sayi", "9"], ["onay2_" + no, "2026-12-01T00:00:00Z"], ["ogrNo", no]]) localStorage.setItem(k, v); } catch (e) {} }, x.no);
  const hazir = () => page.waitForFunction(() => document.querySelector(".hm-lunch-list, .hm-lunch-meta") && document.getElementById("hmWx"), null, { timeout: 30000 });
  await page.goto(URL_); await hazir();
  const y = () => page.evaluate(() => scrollY), dur = () => page.waitForTimeout(250);
  const rota = r => page.waitForFunction(r => document.body.dataset.route === r, r);
  const bas = s => page.evaluate(s => document.querySelector(s).click(), s);
  const kay = async n => { await page.evaluate(n => scrollTo(0, n), n); await dur(); return y(); };
  bak(`${ekran} açılış`, await y(), 0);
  const son = await kay(99999);
  if (son < 100) hatalar.push({ ad: `${ekran}: ana ekran kaydırılamıyor, deneme geçersiz`, son });

  // ana ekrandaki kartlar, alt çubuk ve menü ile gidip alt çubukla dönme
  const YOL = [["#hmExam", "notlar"], ["#hmWx", "hava"], ["#hmAll", "program"], ["[data-ezan-go]", "ezan"], ['#tabbar [data-go="program"]', "program"],
    ...["yemek", "ezan", "harita", "sayac", "hakkinda", "yasal"].map(r => [`#drawer [data-go="${r}"]`, r])];
  let n = 0;
  for (const [s, r] of YOL){
    const yer = await kay(Math.max(40, son - 15 * n++));
    await bas(s); await rota(r); await dur(); bak(`${ekran} ${s} baştan açılır`, await y(), 0);
    await page.evaluate(() => scrollTo(0, 70)); await dur();
    await bas('#tabbar [data-go="ana"]'); await rota("ana"); bak(`${ekran} ${s} dönüş, ilk an`, await y(), yer);
    await dur(); bak(`${ekran} ${s} dönüş`, await y(), yer);
  }
  // arada birkaç sayfa gezip dönme, sonra tarayıcının geri tuşu
  let yer = await kay(son - 20);
  await bas('#tabbar [data-go="program"]'); await dur(); await bas('#tabbar [data-go="notlar"]'); await dur(); await bas('#tabbar [data-go="ana"]'); await dur();
  bak(`${ekran} iki sayfa sonra`, await y(), yer);
  yer = await kay(son - 60); await bas("#hmExam"); await rota("notlar"); await dur();
  await page.evaluate(() => history.back()); await rota("ana"); await dur(); bak(`${ekran} geri tuşu`, await y(), yer);
  await page.evaluate(() => history.forward()); await rota("notlar"); await dur();
  await bas('#tabbar [data-go="ana"]'); await dur(); bak(`${ekran} ileri tuşundan sonra`, await y(), yer);
  // ana ekrandayken "Ana ekran": başa
  await bas('#tabbar [data-go="ana"]'); await dur(); bak(`${ekran} ana ekrandayken yeniden basınca`, await y(), 0);
  await bas('#tabbar [data-go="program"]'); await dur(); await bas('#tabbar [data-go="ana"]'); await dur(); bak(`${ekran} baştayken dönüş`, await y(), 0);
  // site yeniden açılınca: başa
  await kay(son); await bas('#tabbar [data-go="program"]'); await dur();
  await page.goto("about:blank"); await page.goto(URL_); await hazir(); await dur(); bak(`${ekran} yeniden açılış`, await y(), 0);
  await ctx.close();
}
await Promise.all([dene("telefon", { width: 390, height: 844 }), dene("küçük telefon", { width: 360, height: 640 }), dene("bilgisayar", { width: 1280, height: 600 })]);
await browser.close(); srv.close(); rmSync(dir, { recursive: true, force: true });
console.log(JSON.stringify({ kontrol, hata: hatalar.length }));
for (const h of hatalar.slice(0, 20)) console.log(JSON.stringify(h));
process.exit(hatalar.length ? 1 : 0);
