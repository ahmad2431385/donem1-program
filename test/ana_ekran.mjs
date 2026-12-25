// Ana ekran sınır testi: "Şu an", "Sıradaki" ve "Ardından" kartı her öğrenci kaydı için, dersin başladığı ve bittiği
// dakikalarda (ve bir dakika öncesinde) doğru dersi gösteriyor mu?
//
// Kullanım: node test/ana_ekran.mjs --site <klasör> [--gun 2026-12-10,2026-12-11,2026-12-12] [--out sonuc.json] [--yalniz 1,i3]
//
// Beklenen değer sayfanın kodundan bağımsız hesaplanır: o günün listesinden (buildDay) serbest çalışma, öğle arası ve
// tatil dışındaki satırlar alınır; "şu an" = başlangıcı ≤ an < bitişi olan satır, yoksa "sıradaki" = an'dan sonra başlayan
// ilk satır (bugün yoksa 21 güne kadar sonraki ilk dersli gün). Dönem 6: o günü içeren staj, yoksa sıradaki staj.
// Aynı anda iki ders süren (çakışan) dakikalar ayrıca sayılır; sayfanın hangisini seçtiği orada hata sayılmaz.
// Öğrenci numarası kullanılmaz (arayuz_dokum.mjs ile aynı: her farklı kayda sahte numara).
import { createRequire } from "node:module";
import { createServer } from "node:http";
import { readFileSync, writeFileSync, existsSync, mkdtempSync, cpSync, rmSync } from "node:fs";
import { join, extname } from "node:path";
import { tmpdir } from "node:os";
import { pbkdf2Sync } from "node:crypto";
const { chromium } = createRequire(import.meta.url)("playwright");

const arg = (k, v) => { const i = process.argv.indexOf("--" + k); return i > 0 ? process.argv[i + 1] : v; };
const SITE = arg("site", "."), OUT = arg("out", null);
const GUNLER = arg("gun", "2026-12-10,2026-12-11,2026-12-12").split(",");
const YALNIZ = arg("yalniz", "") ? new Set(arg("yalniz").split(",")) : null;

const dir = mkdtempSync(join(tmpdir(), "hs-ana-"));
for (const f of ["index.html", "data.json", "desc.json", "manifest.json", "yemek.json", "yemek.css", "yemek.js", "ezan.json", "ezan.css", "ezan.js", "canli.js", "kampus.json",
  ...["2", "3", "4", "5", "6"].map(n => `d${n}.json`), ...["1", "2", "3", "4", "5", "6"].map(n => `i${n}.json`)])
  if (existsSync(join(SITE, f))) cpSync(join(SITE, f), join(dir, f));
const ISARET = 'window.dispatchEvent(new Event("prog-ready"));';
let html = readFileSync(join(SITE, "index.html"), "utf8");
if (!html.includes(ISARET)) throw new Error("index.html: işaret satırı bulunamadı (prog-ready)");
html = html.replace(ISARET, `window.__T = {buildDay: d => buildDay(d), login: (n, k) => login(n, k), me: () => me, D: () => D,
  istNow: () => istNow(), dayClear: () => dayCache.clear(), rot: () => (typeof myRot === "function" ? myRot() : []),
  home: () => { _renderHome(); const c = document.querySelector("#hmBody .hm-now"); const q = s => { const e = c && c.querySelector(s); return e ? e.textContent.replace(/\\s+/g, " ").trim() : null; };
    return {lab: q(".hm-lab"), h3: q("h3"), meta: q(".hm-meta"), kalan: q(".hm-prog span"), sonraki: q(".hm-next b"), sonrakiLab: q(".hm-next .hm-lab"), sonrakiNe: q(".hm-next .when")}; }};
${ISARET}`);
writeFileSync(join(dir, "index.html"), html);

const ogr = JSON.parse(readFileSync(join(SITE, "ogr.json"), "utf8"));
const d1 = JSON.parse(readFileSync(join(SITE, "data.json"), "utf8"));
const kayitlar = new Map();
for (const r of Object.values(ogr.sk || {})) for (const [k, rec] of Object.entries(r)) { const key = k + "|" + JSON.stringify(rec); if (!kayitlar.has(key)) kayitlar.set(key, { k, rec }); }
const kdf = { salt: ogr.kdf.salt, iter: 1000 };
const sk = {}; let sira = 0; const liste = [];
for (const x of kayitlar.values()){
  if (YALNIZ && !YALNIZ.has(x.k)) continue;
  const no = String(9900000000 + ++sira);
  sk[pbkdf2Sync(no, Buffer.from(kdf.salt, "hex"), kdf.iter, 32, "sha256").toString("hex").slice(0, 24)] = { [x.k]: x.rec };
  liste.push({ ...x, no });
}
writeFileSync(join(dir, "ogr.json"), JSON.stringify({ v: 1, kdf, sk }));
d1.kdf = kdf; d1.sk = {};
writeFileSync(join(dir, "data.json"), JSON.stringify(d1));

const TUR = { ".html": "text/html; charset=utf-8", ".json": "application/json", ".js": "text/javascript", ".css": "text/css" };
const srv = createServer((q, r) => {
  const p = decodeURIComponent(new URL(q.url, "http://x").pathname), f = join(dir, p === "/" ? "index.html" : p);
  if (!f.startsWith(dir) || !existsSync(f)) { r.writeHead(404); return r.end(); }
  r.writeHead(200, { "content-type": TUR[extname(f)] || "application/octet-stream" }); r.end(readFileSync(f));
});
await new Promise(ok => srv.listen(0, "127.0.0.1", ok));
const URL_ = `http://127.0.0.1:${srv.address().port}/`;

const browser = await chromium.launch();
const ctx = await browser.newContext({ timezoneId: "Europe/Istanbul", locale: "tr-TR" });
await ctx.route(u => !String(u).startsWith(URL_), r => r.abort());
const page = await ctx.newPage();
const hatalar = [];
page.on("pageerror", e => hatalar.push(String(e.message || e)));
await page.clock.install({ time: new Date(GUNLER[0] + "T09:00:00+03:00") });
await page.addInitScript(() => { try { localStorage.setItem("yasalOkundu2", "1"); } catch (e) {} });
await page.goto(URL_ + "?giris");
await page.waitForFunction(() => window.__T, null, { timeout: 30000 });

const M = s => s ? +s.slice(0, 2) * 60 + +s.slice(3, 5) : null;
const hhmm = m => `${String(Math.floor(m / 60)).padStart(2, "0")}:${String(m % 60).padStart(2, "0")}`;
const ekleGun = (d, n) => new Date(Date.parse(d + "T12:00:00Z") + n * 864e5).toISOString().slice(0, 10);
const gercek = L => L.filter(x => x.kind !== "free" && x.kind !== "lunch" && x.kind !== "hol" && x.s).sort((a, b) => M(a.s) - M(b.s));
const norm = s => String(s || "").replace(/\s+/g, " ").trim();

const sonuc = { gunler: GUNLER, kontrol: 0, hata: [], cakisma: 0, bitissiz: [] };
for (const x of liste){
  // kaydın günleri (saat önemsiz: içerik saate bağlı değil)
  await page.clock.setFixedTime(new Date(GUNLER[0] + "T09:00:00+03:00"));
  const gun = await page.evaluate(async ({ no, k, gunler }) => {
    const T = window.__T; const g = await T.login(no, k); if (g !== true) return { hata: JSON.stringify(g) };
    T.dayClear(); const out = {};
    const al = o => ({ kind: o.kind, s: o.s || null, e: o.e || null, title: o.title });
    for (const d0 of gunler) for (let i = 0; i <= 22; i++){ const d = new Date(Date.parse(d0 + "T12:00:00Z") + i * 864e5).toISOString().slice(0, 10); if (!out[d]) out[d] = T.buildDay(d).map(al); }
    return { gun: out, d: T.me().d, rot: T.rot().map(s => ({ ad: s.ad, b: s.b, e: s.e })) };
  }, { no: x.no, k: x.k, gunler: GUNLER });
  if (gun.hata){ sonuc.hata.push({ k: x.k, rec: x.rec, hata: "giriş " + gun.hata }); continue; }
  for (const d of GUNLER){
    const R = gercek(gun.gun[d] || []);
    for (const it of R) if (!it.e) sonuc.bitissiz.push({ k: x.k, d, s: it.s, title: it.title });
    const anlar = new Set([M("06:00"), M("23:30")]);
    for (const it of R){ for (const m of [M(it.s) - 1, M(it.s), M(it.s) + 1]) anlar.add(m); if (it.e) for (const m of [M(it.e) - 1, M(it.e)]) anlar.add(m); }
    for (const m of [...anlar].filter(m => m >= 0 && m < 1440).sort((a, b) => a - b)){
      // beklenen
      let bek;
      if (gun.d === 6){
        const st = gun.rot.find(s => s.b <= d && d <= s.e), nx = gun.rot.find(s => s.b > d);
        bek = st ? { mod: "Şu an", baslik: st.ad } : nx ? { mod: "Sıradaki staj", baslik: nx.ad } : { mod: "Şu an", baslik: null };
      } else {
        const suren = R.filter(it => it.e && M(it.s) <= m && m < M(it.e));
        if (suren.length > 1) sonuc.cakisma++;
        if (suren.length){
          bek = { mod: "Şu an", baslik: suren.map(it => it.title), coklu: suren.length > 1 };
        } else {
          let nx = R.find(it => M(it.s) > m), nd = d;
          for (let i = 1; i <= 21 && !nx; i++){ nd = ekleGun(d, i); nx = gercek(gun.gun[nd] || [])[0]; }
          bek = nx ? { mod: "Sıradaki", baslik: [nx.title], gun: nd } : { mod: "yok", baslik: null };
        }
      }
      await page.clock.setFixedTime(new Date(`${d}T${hhmm(m)}:00+03:00`));
      const g = await page.evaluate(() => { window.__T.dayClear(); return window.__T.home(); });
      sonuc.kontrol++;
      const lab = norm(g.lab), h3 = norm(g.h3);
      let ok;
      if (gun.d === 6) ok = bek.baslik ? lab.startsWith(bek.mod) && h3 === norm(bek.baslik) : /Rotasyon tablosunda/.test(h3);
      else if (bek.mod === "yok") ok = /Yakında kayıtlı dersin yok/.test(h3);
      else ok = lab.startsWith(bek.mod) && bek.baslik.some(t => norm(t) === h3);
      if (!ok) sonuc.hata.push({ k: x.k, rec: x.rec, an: `${d} ${hhmm(m)}`, beklenen: bek, sayfa: { lab, h3, sonraki: g.sonraki, kalan: g.kalan } });
    }
  }
}
sonuc.sayfaHatalari = [...new Set(hatalar)];
await browser.close(); srv.close(); rmSync(dir, { recursive: true, force: true });
if (OUT) writeFileSync(OUT, JSON.stringify(sonuc, null, 1));
console.log(JSON.stringify({ kayit: liste.length, kontrol: sonuc.kontrol, hata: sonuc.hata.length, cakisanDakika: sonuc.cakisma,
  bitissizDers: sonuc.bitissiz.length, sayfaHatasi: sonuc.sayfaHatalari.length }));
for (const h of sonuc.hata.slice(0, 12)) console.log(JSON.stringify(h));
process.exit(sonuc.hata.length || sonuc.sayfaHatalari.length ? 1 : 0);
