// 18.00 kuralı testi: saat 18.00'den sonra ana ekrandaki öğle yemeği ve günün dersleri kartı, Program sekmesi ve
// "Programın tamamı" düğmesi sonraki günü gösteriyor mu; 18.00'den önce bugünde kalıyor mu?
//
// Kullanım: node test/aksam.mjs [--site <klasör>]
//
// "Sonraki gün" = yarın; yarın ders yoksa (hafta sonu, tatil) sonraki ilk dersli gün. Dönem 6: sonraki ilk iş günü.
// Hafta sonu kuralı da burada denenir: cumartesi ve pazar, o gün ders yoksa Program gündüz de sonraki dersli günü açar.
// Beklenen gün buildDay çıktısından burada ayrıca hesaplanır. Her dönemden bir kayıt, sahte numarayla kullanılır;
// yemek menüsü test için uydurulur (gerçek menü her ay değişir).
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
const ISARET = 'window.dispatchEvent(new Event("prog-ready"));';
const html = readFileSync(join(SITE, "index.html"), "utf8");
if (!html.includes(ISARET)) throw new Error("index.html: işaret satırı bulunamadı (prog-ready)");
writeFileSync(join(dir, "index.html"), html.replace(ISARET, `window.__T = {buildDay: d => buildDay(d), d: () => me && me.d};\n${ISARET}`));

const ogun = t => ({ breakfast: null, lunch: { items: [t] }, dinner: null });
writeFileSync(join(dir, "yemek.json"), JSON.stringify({ schemaVersion: 1, updatedAt: "2026-12-22", source: [],
  dates: ["2026-12-22", "2026-12-23", "2026-12-24", "2026-12-25", "2026-12-28"].map(date => ({ date, meals: ogun("Menü " + date) })) }));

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

const ekle = (d, n) => new Date(Date.parse(d + "T12:00:00Z") + n * 864e5).toISOString().slice(0, 10);
const an = (d, s) => new Date(`${d}T${s}:00+03:00`);
const AY = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"];
const hatalar = []; let kontrol = 0;
const esit = (ad, bulunan, beklenen) => { kontrol++; if (bulunan !== beklenen) hatalar.push({ ad, bulunan, beklenen }); };

const browser = await chromium.launch();
async function ac(x, d, s, hash = ""){
  const ctx = await browser.newContext({ timezoneId: "Europe/Istanbul", locale: "tr-TR", viewport: { width: 390, height: 844 } });
  await ctx.route(u => !String(u).startsWith(URL_), r => r.abort());
  const page = await ctx.newPage();
  page.on("pageerror", e => hatalar.push({ ad: `${x.k} ${d} ${s}`, sayfaHatasi: String(e.message || e) }));
  await page.clock.install({ time: an(d, s) });
  await page.clock.setFixedTime(an(d, s));
  await page.addInitScript(no => { try { for (const [k, v] of [["yasalOkundu2", "1"], ["haber_yemek_sayi", "9"], ["haber_d6_sayi", "9"], ["onay2_" + no, "2026-12-01T00:00:00Z"], ["ogrNo", no]]) localStorage.setItem(k, v); } catch (e) {} }, x.no);
  await page.goto(URL_ + hash);
  await page.waitForFunction(() => window.__T && window.__T.d() && document.querySelector(".hm-lunch-list, .hm-lunch-meta"), null, { timeout: 30000 });
  return { ctx, page };
}
const git = (page, r) => page.evaluate(r => document.querySelector(`#tabbar [data-go="${r}"]`).click(), r);
const gun = page => page.evaluate(() => document.getElementById("datePick").value);
async function beklenenGun(page, d){
  if (await page.evaluate(() => window.__T.d()) === 6){ let g = ekle(d, 1); while ([0, 6].includes(new Date(g + "T12:00:00Z").getUTCDay())) g = ekle(g, 1); return g; }
  for (let i = 1; i <= 21; i++){
    const g = ekle(d, i);
    if (await page.evaluate(g => window.__T.buildDay(g).some(x => !["free", "lunch", "hol"].includes(x.kind)), g)) return g;
  }
  return ekle(d, 1);
}
const kart = page => page.evaluate(() => ({ yemek: document.querySelector(".hm-lunch-list")?.textContent || "", yemekBas: document.querySelector(".hm-lunch-title").textContent.replace(/^\S+\s/, ""),
  gunBas: document.querySelector(".hm-day h4").textContent }));

for (const x of liste){
  // 18.00'den önce ve tam 18.00'de; Salı (yarın dersli) ve Cuma (yarın hafta sonu); Cumartesi ve Pazar gündüz
  for (const [d, s, menu, bas] of [["2026-12-22", "17:59", "2026-12-22", "Bugün öğle"], ["2026-12-22", "18:00", "2026-12-23", "Yarın öğle"],
    ["2026-12-25", "18:00", "2026-12-28", "Pazartesi öğle"],
    ["2026-12-26", "10:00", "2026-12-28", "Pazartesi öğle"], ["2026-12-27", "10:00", "2026-12-28", "Yarın öğle"]]){
    const { ctx, page } = await ac(x, d, s), ad = `${x.k} ${d} ${s}`;
    const aksam = s >= "18:00" || [0, 6].includes(new Date(d + "T12:00:00Z").getUTCDay()), bek = aksam ? await beklenenGun(page, d) : d, k = await kart(page);
    esit(ad + " yemek", k.yemek, "Menü " + menu);
    // kartların sırası her dönemde aynı: üstte şu an ve liste, altta dört kart
    esit(ad + " kart sırası", await page.evaluate(() => [...document.querySelectorAll("#hmBody :is(.hm-now, .hm-day, .hm-lunch, .hm-ezan, .hm-exam, .hm-wx)")].map(e => ["now", "day", "lunch", "ezan", "exam", "wx"].find(c => e.classList.contains("hm-" + c))).join(" ")), "now day lunch ezan exam wx");
    esit(ad + " yemek başlığı", k.yemekBas, bas);
    if (aksam && await page.evaluate(() => window.__T.d()) !== 6)
      esit(ad + " günün dersleri", k.gunBas.startsWith("Yarın") ? ekle(d, 1) : k.gunBas.startsWith(`${+bek.slice(8)} ${AY[+bek.slice(5, 7) - 1]}`) ? bek : k.gunBas, bek);
    await git(page, "program"); esit(ad + " Program sekmesi", await gun(page), bek);
    // elle başka güne gidilse de "Programın tamamı" kurala uyan günü açar
    await page.evaluate(() => { document.getElementById("next").click(); document.getElementById("next").click(); });
    await git(page, "ana"); await page.evaluate(() => document.getElementById("hmAll").click());
    await page.waitForFunction(() => document.body.dataset.route === "program");
    esit(ad + " Programın tamamı", await gun(page), bek);
    await ctx.close();
  }
}
{ // tek kayıtla: sayfa gündüzden açık kalmışsa, doğrudan bağlantı, elle seçilen gün
  const x = liste.find(x => x.k === "1") || liste[0], d = "2026-12-22";
  let { ctx, page } = await ac(x, d, "14:00");
  const bek = await beklenenGun(page, d);
  await git(page, "program"); esit("gündüz Program", await gun(page), d);
  await git(page, "ana"); await page.clock.setFixedTime(an(d, "18:30"));
  await git(page, "program"); esit("gündüzden açık sayfa, 18.30'da Program", await gun(page), bek);
  await page.evaluate(() => document.getElementById("todayBtn").click()); esit("Bugün düğmesi", await gun(page), d);
  await git(page, "ana"); await git(page, "program"); esit("elle seçilen gün korunur", await gun(page), d);
  await ctx.close();
  ({ ctx, page } = await ac(x, d, "20:00", "#program"));
  esit("#program bağlantısı 20.00", await gun(page), bek);
  await ctx.close();
  // hafta sonu: "Bugüne dön" cumartesiyi açar, seçim korunur; şeritten pazartesiye dönülür
  ({ ctx, page } = await ac(x, "2026-12-26", "10:00", "#program"));
  const dugme = () => page.evaluate(() => document.getElementById("todayBtn").textContent);
  esit("cumartesi #program", await gun(page), "2026-12-28"); esit("cumartesi düğme", await dugme(), "Bugüne dön");
  await page.evaluate(() => document.getElementById("todayBtn").click());
  esit("cumartesi Bugüne dön", await gun(page), "2026-12-26"); esit("cumartesi düğme, bugünde", await dugme(), "Bugün");
  await git(page, "ana"); await git(page, "program"); esit("elle seçilen cumartesi korunur", await gun(page), "2026-12-26");
  await page.evaluate(() => document.querySelector("#week .wd").click()); esit("şeritten pazartesi", await gun(page), "2026-12-28");
  await ctx.close();
}
await browser.close(); srv.close(); rmSync(dir, { recursive: true, force: true });
console.log(JSON.stringify({ kayit: liste.length, kontrol, hata: hatalar.length }));
for (const h of hatalar.slice(0, 20)) console.log(JSON.stringify(h));
process.exit(hatalar.length ? 1 : 0);
