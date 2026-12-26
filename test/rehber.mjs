// Yenilikler rehberi testi: ilk açılışta öneri, bütün adımların sırası, ışığın doğru yeri göstermesi, vegan ve amfi düğmelerinin
// rehber içinde denenmesi, gerçek kaydırma hareketleriyle ilerleme, "Şimdi değil", geri tuşu, Dönem 6 ve bilgisayar görünümü.
//
// Kullanım: node test/rehber.mjs [--site <klasör>] [--resim <klasör>]
import { createRequire } from "node:module";
import { createServer } from "node:http";
import { readFileSync, writeFileSync, existsSync, mkdtempSync, cpSync, rmSync } from "node:fs";
import { join, extname } from "node:path";
import { tmpdir } from "node:os";
import { pbkdf2Sync } from "node:crypto";
const { chromium } = createRequire(import.meta.url)("playwright");

const arg = (k, v) => { const i = process.argv.indexOf("--" + k); return i > 0 ? process.argv[i + 1] : v; };
const SITE = arg("site", ".");
const dir = mkdtempSync(join(tmpdir(), "hs-rehber-"));
for (const f of ["data.json", "desc.json", "manifest.json", "yemek.css", "yemek.js", "ezan.json", "ezan.css", "ezan.js", "rehber.css", "rehber.js", "canli.js", "kampus.json",
  ...["2", "3", "4", "5", "6"].map(n => `d${n}.json`), ...["1", "2", "3", "4", "5", "6"].map(n => `i${n}.json`)])
  if (existsSync(join(SITE, f))) cpSync(join(SITE, f), join(dir, f));
cpSync(join(SITE, "index.html"), join(dir, "index.html"));
for (const f of ["sayac", "tanitim", "icon.svg"]) cpSync(join(SITE, f), join(dir, f), { recursive: true });

// menü bugünden başlayarak 10 gün: normal ve vegan
const gun = i => new Date(Date.now() + 108e5 + i * 864e5).toISOString().slice(0, 10), L4 = t => ["Çorba", "Ana yemek", "Pilav", "Tatlı"].map(x => `${t} ${x}`);
writeFileSync(join(dir, "yemek.json"), JSON.stringify({ schemaVersion: 1, updatedAt: gun(0), source: [],
  dates: Array.from({ length: 10 }, (_, i) => ({ date: gun(i), meals: { breakfast: null, lunch: { items: L4("Normal") }, vegan: { items: L4("Vegan") }, dinner: null } })) }));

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

const TUR = { ".html": "text/html; charset=utf-8", ".json": "application/json", ".js": "text/javascript", ".css": "text/css", ".svg": "image/svg+xml" };
const srv = createServer((q, r) => {
  const p = decodeURIComponent(new URL(q.url, "http://x").pathname), f = join(dir, p.endsWith("/") ? p + "index.html" : p);
  if (!f.startsWith(dir) || !existsSync(f)) { r.writeHead(404); return r.end(); }
  r.writeHead(200, { "content-type": TUR[extname(f)] || "application/octet-stream" }); r.end(readFileSync(f));
});
await new Promise(ok => srv.listen(0, "127.0.0.1", ok));
const URL_ = `http://127.0.0.1:${srv.address().port}/`;

const hatalar = []; let kontrol = 0;
const bak = (ad, bulunan, beklenen) => { kontrol++; if (bulunan !== beklenen) hatalar.push({ ad, bulunan, beklenen }); };
const RESIM = arg("resim", ""), browser = await chromium.launch(), D2 = liste.find(x => x.k === "2") || liste[0], D6 = liste.find(x => x.k === "6");

async function ac(ad, viewport, x, { mobil = true, tema = "light", kayit = [] } = {}){
  const ctx = await browser.newContext({ timezoneId: "Europe/Istanbul", locale: "tr-TR", viewport, hasTouch: mobil, isMobile: mobil, deviceScaleFactor: RESIM ? 2 : 1, colorScheme: tema });
  await ctx.route(u => !String(u).startsWith(URL_), r => r.abort());
  const page = await ctx.newPage();
  page.on("pageerror", e => /yüklenemedi/.test(e.message) || hatalar.push({ ad: ad + " sayfa hatası", hata: String(e.message || e) }));
  await page.addInitScript(k => { try { for (const [a, b] of k) if (localStorage.getItem(a) === null) localStorage.setItem(a, b); } catch (e) {} },
    [["yasalOkundu2", "1"], ["onay2_" + x.no, "2026-12-01T00:00:00Z"], ["ogrNo", x.no], ["ogrDonem", x.k], ...kayit]);
  await page.goto(URL_);
  const b = (n, v, w) => bak(`${ad} ${n}`, v, w), dur = (n = 350) => page.waitForTimeout(n);
  const baslik = () => page.evaluate(() => document.querySelector("#rhBaslik")?.textContent ?? null);
  const bekle = async t => { try { await page.waitForFunction(t => (document.querySelector("#rhBaslik")?.textContent ?? null) === t, t, { timeout: 9000 }); } catch (e) { b("beklenen adım", await baslik(), t); } await dur(450); };
  const bas = y => page.click(`[data-rh="${y}"]`);
  const resim = async n => { if (RESIM) await page.screenshot({ path: join(RESIM, `${ad}-${n}.png`) }); };
  // ışık hedefin üstünde, hedef ve kart ekranda, kart hedefi örtmüyor
  const yer = async sec => b(`${sec} yerinde`, await page.evaluate(s => {
    const R = q => document.querySelector(q).getBoundingClientRect(), h = R(s), i = R(".rh-isik"), k = R(".rh-kart"), o = [];
    if (Math.abs(i.left + 6 - h.left) > 2 || Math.abs(i.top + 6 - h.top) > 2 || Math.abs(i.width - 12 - h.width) > 3) o.push("ışık kaymış");
    if (h.top < 0 || h.bottom > innerHeight) o.push("hedef ekranda değil");
    if (k.top < 0 || k.bottom > innerHeight || k.left < 0 || k.right > document.documentElement.clientWidth) o.push("kart taşıyor");
    if (k.top < h.bottom && k.bottom > h.top && k.left < h.right && k.right > h.left) o.push("kart hedefi örtüyor");
    if (document.querySelector(".rh-ok").hidden) o.push("ok yok");
    return o.join(", ") || "tamam";
  }, sec), "tamam");
  const kay = async (x0, x1, y = 300) => { const c = await ctx.newCDPSession(page), T = (type, x) => c.send("Input.dispatchTouchEvent", { type, touchPoints: x === undefined ? [] : [{ x, y }] });
    await T("touchStart", x0); for (let i = 1; i <= 10; i++){ await T("touchMove", x0 + (x1 - x0) * i / 10); await dur(16); } await T("touchEnd"); await dur(200); };
  return { ctx, page, b, dur, baslik, bekle, bas, resim, yer, kay };
}
const rota = p => p.evaluate(() => document.body.dataset.route), menu = p => p.evaluate(() => document.getElementById("drawer").classList.contains("open"));

async function telefon(ad, viewport, sec){
  const { ctx, page, b, dur, baslik, bekle, bas, resim, yer, kay } = await ac(ad, viewport, D2, sec), W = viewport.width;
  await bekle("Hemsefer’de yeni neler var?"); await resim("00-davet");
  await dur(2500); b("tanıtım afişi rehberle çıkmaz", await page.evaluate(() => document.getElementById("afis").open), false);
  await bas("basla"); await bekle("Yemek kartı"); await yer(".hm-lunch"); await resim("01");
  await kay(W - 30, W - 200); b("sırası gelmeden menü açılmaz", await menu(page), false);
  await bas("ileri"); await bekle("Vegan menü"); await yer(".hm-lunch [data-yemek-vegan]"); await resim("02");
  const tikla = async s => { const r = await page.evaluate(s => { const r = document.querySelector(s).getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; }, s); await page.touchscreen.tap(...r); await dur(); };
  await tikla(".hm-lunch [data-yemek-vegan]"); b("vegan denenir", await page.evaluate(() => document.querySelector(".hm-lunch-list").textContent.includes("Vegan Çorba")), true); await yer(".hm-lunch [data-yemek-vegan]");
  await tikla(".hm-lunch [data-yemek-vegan]"); b("normale döner", await page.evaluate(() => document.querySelector(".hm-lunch-list").textContent.includes("Normal Çorba")), true); b("deneme adımı değiştirmez", await baslik(), "Vegan menü");
  await bas("ileri"); await bekle("Yemek Takvimi"); b("yemek sekmesi", await rota(page), "yemek"); await yer(".ym-calendar"); await resim("03");
  await bas("ileri"); await bekle("Normal ya da vegan"); await yer(".ym-sec"); await resim("04");
  await tikla('.ym-sec [data-yemek-vegan="1"]'); b("takvimde vegan", await page.evaluate(() => document.querySelector("#yemekView").textContent.includes("Vegan Çorba")), true); await tikla('.ym-sec [data-yemek-vegan="0"]');
  await bas("ileri"); await bekle("Ana ekrana dön"); await resim("05");
  await kay(W - 30, W - 200); b("yanlış kenar menüyü açmaz", await menu(page), false);
  await kay(40, 220); await bekle("Ezan kartı"); b("kaydırınca ana ekran", await rota(page), "ana"); await yer(".hm-ezan"); await resim("06");
  await bas("geri"); await bekle("Ana ekrana dön"); b("geri: yemek sekmesi", await rota(page), "yemek"); await bas("ileri"); await bekle("Ezan kartı");
  await tikla(".hm-ezan"); await bekle("Ezan Vakti sekmesi"); b("ezan sekmesi", await rota(page), "ezan"); await yer(".ez-gunes"); await resim("07");
  await bas("ileri"); await bekle("Amfi derslerini gizle"); await yer("#amfiGizle"); await resim("08");
  b("eski amfi kartı kapanır", await page.evaluate(() => document.getElementById("amfiTanit").hidden), true);
  await tikla("#amfiGizle"); b("amfi denenir", await page.getAttribute("#amfiGizle", "aria-pressed"), "true"); await yer("#amfiGizle"); await tikla("#amfiGizle"); b("amfi geri gelir", await page.getAttribute("#amfiGizle", "aria-pressed"), "false");
  await bas("ileri"); await bekle("Menüyü aç"); await resim("09"); await kay(W - 30, W - 210); await bekle("Menüyü kapat"); b("menü açık", await menu(page), true); await resim("10");
  await kay(W * .3, W * .3 + 180); await bekle("Hepsi bu kadar"); b("menü kapalı", await menu(page), false); await resim("11");
  await bas("geri"); await bekle("Menüyü kapat"); b("geri: menü yeniden açık", await menu(page), true); await bas("ileri"); await bekle("Hepsi bu kadar");
  await bas("kapat"); await dur(); b("rehber kapanır", await baslik(), null); b("ana ekranda biter", await rota(page), "ana");
  await page.evaluate(() => sessionStorage.clear()); await page.reload(); await dur(4000); b("bir daha önerilmez", await baslik(), null);
  // Kılavuz'dan yeniden
  if (await page.evaluate(() => document.getElementById("afis").open)) await page.click("#afisSonra");
  await page.evaluate(() => { location.hash = "#kilavuz"; }); await dur(); await resim("12-kilavuz"); await page.click("[data-rehber-ac]"); await bekle("Yemek kartı");
  await bas("ileri"); await bekle("Vegan menü"); await bas("ileri"); await bekle("Yemek Takvimi"); await page.goBack(); await dur(700); b("telefonun geri tuşu rehberi kapatır", await baslik(), null);
  await ctx.close();
}
async function simdiDegil(){
  const { ctx, page, b, dur, baslik, bekle, bas } = await ac("şimdi değil", { width: 390, height: 844 }, D2);
  await bekle("Hemsefer’de yeni neler var?"); await bas("kapat"); await dur(); b("kapanır", await baslik(), null);
  await page.reload(); await dur(4000); b("yenileyince çıkmaz", await baslik(), null);
  await page.evaluate(() => sessionStorage.clear()); await page.reload(); await bekle("Hemsefer’de yeni neler var?"); await page.keyboard.press("Escape"); await dur(); b("Escape kapatır", await baslik(), null);
  await page.evaluate(() => sessionStorage.clear()); await page.reload(); await dur(4000); b("üçüncü açılışta çıkmaz", await baslik(), null);
  await ctx.close();
}
async function sira(ad, viewport, x, sec, beklenen){
  const { ctx, page, b, dur, baslik, bekle, bas, resim, yer } = await ac(ad, viewport, x, sec);
  await bekle("Hemsefer’de yeni neler var?"); await resim("00-davet"); await bas("basla"); const gez = [];
  for (let i = 0; i < 14; i++){
    await dur(1100); gez.push(await baslik()); await resim(String(i + 1).padStart(2, "0"));
    const h = { "Yemek kartı": ".hm-lunch", "Vegan menü": ".hm-lunch [data-yemek-vegan]", "Yemek Takvimi": ".ym-calendar", "Normal ya da vegan": ".ym-sec", "Ezan kartı": ".hm-ezan", "Ezan Vakti sekmesi": ".ez-gunes", "Amfi derslerini gizle": "#amfiGizle" }[gez.at(-1)];
    if (h) await yer(h);
    if (gez.at(-1) === "Hepsi bu kadar") break; await bas("ileri");
  }
  b("adımlar", gez.join(" > "), beklenen); await ctx.close();
}
const Y = "Yemek kartı > Vegan menü > Yemek Takvimi > Normal ya da vegan > ", E = "Ezan kartı > Ezan Vakti sekmesi > ", S = "Hepsi bu kadar";
await telefon("telefon", { width: 384, height: 832 });
await Promise.all([telefon("küçük", { width: 360, height: 640 }, { tema: "dark" }), simdiDegil()]);
await Promise.all([sira("bilgisayar", { width: 1280, height: 800 }, D2, { mobil: false }, Y + E + "Amfi derslerini gizle > " + S),
  D6 && sira("dönem6", { width: 390, height: 844 }, D6, {}, Y + "Ana ekrana dön > " + E + "Menüyü aç > Menüyü kapat > " + S)]);
await browser.close(); srv.close(); rmSync(dir, { recursive: true, force: true });
console.log(JSON.stringify({ kontrol, hata: hatalar.length }));
for (const h of hatalar.slice(0, 40)) console.log(JSON.stringify(h));
process.exit(hatalar.length ? 1 : 0);
