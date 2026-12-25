// Arayüz dökümü: sayfayı gerçek tarayıcıda (Chromium) açar, her farklı öğrenci kaydıyla giriş yapar ve
// öğrencinin gördüğü programı (her gün için buildDay), yaklaşan sınavları ve Sınav·Not verisini JSON'a yazar.
//
// Kullanım: node test/arayuz_dokum.mjs --site <klasör> --out <dosya.json> [--bugun 2026-12-10] [--bas 2026-08-24] [--son 2027-07-16] [--yalniz 1,i3]
//
// - <klasör>: yayınlanacak dosyaların bulunduğu klasör (index.html, data.json, d2..d6.json, i1..i6.json, ogr.json).
//   Sayfa yerel kipte açılır (durum.json yok): veriyi düz dosyalardan okur. Yayınlanan sayfayla aynı kod çalışır;
//   yalnız sonuna, iç fonksiyonlara erişmek için bir satır eklenir (test kopyasında, yayına gitmez).
// - Öğrenci numaraları kullanılmaz: ogr.json'daki her farklı kayıt için sahte bir numara üretilir, giriş dizini
//   o numaraların karmasıyla yeniden yazılır. Aynı kayda sahip öğrenciler sayfada birebir aynı programı görür.
import { createRequire } from "node:module";
import { createServer } from "node:http";
import { readFileSync, writeFileSync, existsSync, mkdtempSync, cpSync, rmSync } from "node:fs";
import { join, extname } from "node:path";
import { tmpdir } from "node:os";
import { pbkdf2Sync } from "node:crypto";
const { chromium } = createRequire(import.meta.url)("playwright");   // NODE_PATH ile kurulu sürüm de bulunur

const arg = (k, v) => { const i = process.argv.indexOf("--" + k); return i > 0 ? process.argv[i + 1] : v; };
const SITE = arg("site", "."), OUT = arg("out", "out/arayuz.json");
const BUGUN = arg("bugun", null), BAS = arg("bas", "2026-08-24"), SON = arg("son", "2027-07-16");
const TZ = arg("tz", "Europe/Istanbul");
const YALNIZ = arg("yalniz", "") ? new Set(arg("yalniz").split(",")) : null;

// test kopyası
const dir = mkdtempSync(join(tmpdir(), "hs-site-"));
for (const f of ["index.html", "data.json", "desc.json", "manifest.json", "yemek.json", "yemek.css", "yemek.js", "ezan.json", "ezan.css", "ezan.js", "canli.js", "kampus.json",
  ...["2", "3", "4", "5", "6"].map(n => `d${n}.json`), ...["1", "2", "3", "4", "5", "6"].map(n => `i${n}.json`)])
  if (existsSync(join(SITE, f))) cpSync(join(SITE, f), join(dir, f));
if (existsSync(join(SITE, "sayac"))) cpSync(join(SITE, "sayac"), join(dir, "sayac"), { recursive: true });

const ISARET = 'window.dispatchEvent(new Event("prog-ready"));';
let html = readFileSync(join(SITE, "index.html"), "utf8");
if (!html.includes(ISARET)) throw new Error("index.html: işaret satırı bulunamadı (prog-ready)");
html = html.replace(ISARET, `window.__T = {buildDay: d => buildDay(d), login: (n, k) => login(n, k), me: () => me, D: () => D,
  istNow: () => istNow(), yaklasan: () => yaklasanSinavlar(D, g => !g || hit(g), me.d), teyit: () => teyitler(),
  dayClear: () => dayCache.clear(), home: () => { try { _renderHome(); const v = document.getElementById("homeView"); return v ? v.textContent.replace(/\\s+/g, " ").trim() : ""; } catch (e) { return "HATA: " + e.message; } }};
${ISARET}`);
// Sınav·Not modülü: ders listesi ve her dersin sınav satırları (öğrencinin gördüğü "Sınav tarihleri" kutusu)
const ISARET2 = "window.ntRefresh = () => {";
if (!html.includes(ISARET2)) throw new Error("index.html: işaret satırı bulunamadı (ntRefresh)");
html = html.replace(ISARET2, `window.__NT = {sinavlar: n => (DEFS[n] || []).map(c => { let x = null; try { x = sinavOf(c, n); } catch (e) { x = {hata: String(e.message)}; } return {id: c.id, n: c.n, x}; }), en: () => EN};
${ISARET2}`);
writeFileSync(join(dir, "index.html"), html);

// giriş dizini: her farklı kayıt için sahte numara
const ogr = JSON.parse(readFileSync(join(SITE, "ogr.json"), "utf8"));
const d1 = JSON.parse(readFileSync(join(SITE, "data.json"), "utf8"));
const kayitlar = new Map();   // "k|json" -> {k, rec, n (öğrenci sayısı)}
const ekle = (k, rec) => { const key = k + "|" + JSON.stringify(rec); const x = kayitlar.get(key); if (x) x.n++; else kayitlar.set(key, { k, rec, n: 1 }); };
for (const r of Object.values(ogr.sk || {})) for (const [k, rec] of Object.entries(r)) ekle(k, rec);
const kdf = { salt: ogr.kdf.salt, iter: 1000 };
const sk = {}; let sira = 0; const liste = [];
for (const x of kayitlar.values()){
  if (YALNIZ && !YALNIZ.has(x.k)) continue;
  const no = String(9900000000 + ++sira);
  const h = pbkdf2Sync(no, Buffer.from(kdf.salt, "hex"), kdf.iter, 32, "sha256").toString("hex").slice(0, 24);
  sk[h] = { [x.k]: x.rec };
  liste.push({ ...x, no });
}
writeFileSync(join(dir, "ogr.json"), JSON.stringify({ v: 1, kdf, sk }));
d1.kdf = kdf; d1.sk = {};
writeFileSync(join(dir, "data.json"), JSON.stringify(d1));

// yerel sunucu
const TUR = { ".html": "text/html; charset=utf-8", ".json": "application/json", ".js": "text/javascript", ".css": "text/css", ".svg": "image/svg+xml", ".png": "image/png" };
const srv = createServer((q, r) => {
  const p = decodeURIComponent(new URL(q.url, "http://x").pathname);
  const f = join(dir, p === "/" ? "index.html" : p);
  if (!f.startsWith(dir) || !existsSync(f)) { r.writeHead(404); return r.end(); }
  r.writeHead(200, { "content-type": TUR[extname(f)] || "application/octet-stream" }); r.end(readFileSync(f));
});
await new Promise(ok => srv.listen(0, "127.0.0.1", ok));
const URL_ = `http://127.0.0.1:${srv.address().port}/`;

const tarih = [];
for (let t = Date.parse(BAS + "T12:00:00Z"); t <= Date.parse(SON + "T12:00:00Z"); t += 864e5) tarih.push(new Date(t).toISOString().slice(0, 10));

const browser = await chromium.launch();
const ctx = await browser.newContext({ timezoneId: TZ, locale: "tr-TR" });
// dış istekler (hava durumu, harita …) kesilir: test yalnız yerel veriyle çalışır
await ctx.route(u => !String(u).startsWith(URL_), r => r.abort());
const page = await ctx.newPage();
const hatalar = [];
page.on("pageerror", e => hatalar.push(String(e.message || e)));
if (BUGUN) await page.clock.install({ time: new Date(BUGUN + "T09:00:00+03:00") });
await page.addInitScript(() => { try { localStorage.setItem("yasalOkundu2", "1"); } catch (e) {} });
await page.goto(URL_ + "?giris");
await page.waitForFunction(() => window.__T, null, { timeout: 30000 });

const sonuc = { olusturma: new Date().toISOString(), bugun: BUGUN, tz: TZ, tarih: [BAS, SON], kayitlar: [] };
for (const x of liste){
  const r = await page.evaluate(async ({ no, k, tarih }) => {
    const T = window.__T;
    const g = await T.login(no, k);
    if (g !== true) return { hata: "giriş: " + JSON.stringify(g) };
    T.dayClear();
    const gun = {};
    const al = o => { const y = {}; for (const a of ["kind", "s", "e", "title", "sub", "where", "whereSrc", "hoca", "dilim", "note", "src", "grp", "online", "cancelled", "changed"]) if (o[a] != null && o[a] !== "") y[a] = o[a]; return y; };
    for (const d of tarih){ try { const L = T.buildDay(d); if (L.length) gun[d] = L.map(al); } catch (e){ gun[d] = [{ hata: String(e && e.message || e) }]; } }
    let yak = null, snv = null, ev = null;
    try { yak = T.yaklasan(); } catch (e) { yak = { hata: String(e.message) }; }
    try { snv = window.PROG && window.PROG.sinavlar ? window.PROG.sinavlar() : null; } catch (e) { snv = { hata: String(e.message) }; }
    try { ev = T.home(); } catch (e) { ev = "HATA: " + e.message; }
    const me = T.me();
    let nt = null;
    try { if (me.d <= 5 && window.__NT) nt = window.__NT.sinavlar(me.d); } catch (e) { nt = { hata: String(e.message) }; }
    return { sinavNot: nt, ntEn: window.__NT && window.__NT.en(), me: { d: me.d, k: me.k, g: me.g, a: me.a, p: me.p, tags: me.tags, partial: me.partial }, gun, yaklasan: yak, sinavlar: snv, teyit: T.teyit(), anaEkran: ev };
  }, { no: x.no, k: x.k, tarih });
  sonuc.kayitlar.push({ k: x.k, rec: x.rec, ogrenci: x.n, ...r });
}
sonuc.sayfaHatalari = hatalar;
await browser.close(); srv.close(); rmSync(dir, { recursive: true, force: true });
writeFileSync(OUT, JSON.stringify(sonuc));
const hk = sonuc.kayitlar.filter(x => x.hata);
console.log(JSON.stringify({ kayit: sonuc.kayitlar.length, ogrenci: liste.reduce((a, x) => a + x.n, 0), girisHatasi: hk.length, sayfaHatasi: hatalar.length }));
if (hk.length) console.log(hk.slice(0, 5).map(x => x.k + " " + JSON.stringify(x.rec) + " " + x.hata).join("\n"));
if (hatalar.length) console.log([...new Set(hatalar)].slice(0, 10).join("\n"));
