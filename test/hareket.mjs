// Kaydırma hareketleri ve "yukarı çık" düğmesi testi (dokunmatik telefon): sağ kenardan sola → menü açılır; menü açıkken
// sağa → kapanır; sekmelerde sol kenardan sağa → ana ekran. Dikey kaydırma, ekranın ortası, yana kayan listeler,
// harita, kısa hareket ve giriş sayfası bunları tetiklememeli.
//
// Kullanım: node test/hareket.mjs [--site <klasör>] [--resim <klasör>]
import { createRequire } from "node:module";
import { createServer } from "node:http";
import { readFileSync, writeFileSync, existsSync, mkdtempSync, cpSync, rmSync } from "node:fs";
import { join, extname } from "node:path";
import { tmpdir } from "node:os";
import { pbkdf2Sync } from "node:crypto";
const { chromium } = createRequire(import.meta.url)("playwright");

const arg = (k, v) => { const i = process.argv.indexOf("--" + k); return i > 0 ? process.argv[i + 1] : v; };
const SITE = arg("site", ".");
const dir = mkdtempSync(join(tmpdir(), "hs-hareket-"));
for (const f of ["data.json", "desc.json", "manifest.json", "yemek.css", "yemek.js", "ezan.json", "ezan.css", "ezan.js", "canli.js", "kampus.json",
  ...["2", "3", "4", "5", "6"].map(n => `d${n}.json`), ...["1", "2", "3", "4", "5", "6"].map(n => `i${n}.json`)])
  if (existsSync(join(SITE, f))) cpSync(join(SITE, f), join(dir, f));
cpSync(join(SITE, "index.html"), join(dir, "index.html"));
for (const f of ["sayac", "tanitim", "icon.svg"]) cpSync(join(SITE, f), join(dir, f), { recursive: true });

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
const RESIM = arg("resim", ""), browser = await chromium.launch(), x = liste.find(x => x.k === "2") || liste[0];

async function ac(viewport, no, yol = ""){
  const ctx = await browser.newContext({ timezoneId: "Europe/Istanbul", locale: "tr-TR", viewport, hasTouch: true, isMobile: true, deviceScaleFactor: 2 });
  await ctx.route(u => !String(u).startsWith(URL_), r => r.abort());
  const page = await ctx.newPage();
  page.on("pageerror", e => /yüklenemedi/.test(e.message) || hatalar.push({ ad: "sayfa hatası", hata: String(e.message || e) }));
  await page.addInitScript(no => { try { for (const [k, v] of [["yasalOkundu2", "1"], ["haber_yemek_sayi", "9"], ["haber_d6_sayi", "9"], ["haber_tanitim_sayi", "9"], ...(no ? [["onay2_" + no, "2026-12-01T00:00:00Z"], ["ogrNo", no]] : [])]) localStorage.setItem(k, v); } catch (e) {} }, no);
  await page.goto(URL_ + yol);
  const cdp = await ctx.newCDPSession(page), dur = (n = 350) => page.waitForTimeout(n);
  const kay = async (x0, y0, x1, y1, { birak = true, adim = 10, ms = 16 } = {}) => {
    await cdp.send("Input.dispatchTouchEvent", { type: "touchStart", touchPoints: [{ x: x0, y: y0 }] });
    for (let i = 1; i <= adim; i++){ await cdp.send("Input.dispatchTouchEvent", { type: "touchMove", touchPoints: [{ x: x0 + (x1 - x0) * i / adim, y: y0 + (y1 - y0) * i / adim }] }); await dur(ms); }
    if (birak){ await cdp.send("Input.dispatchTouchEvent", { type: "touchEnd", touchPoints: [] }); await dur(); }
  };
  const birak = async () => { await cdp.send("Input.dispatchTouchEvent", { type: "touchEnd", touchPoints: [] }); await dur(); };
  const menu = () => page.evaluate(() => document.getElementById("drawer").classList.contains("open") && Math.abs(document.getElementById("drawer").getBoundingClientRect().right - innerWidth) < 2);
  const rota = () => page.evaluate(() => document.body.dataset.route);
  const git = async r => { await page.evaluate(r => document.querySelector(`#drawer [data-go="${r}"], #tabbar [data-go="${r}"]`).click(), r); await dur(); };
  const dugme = () => page.evaluate(() => document.getElementById("yukari").classList.contains("on"));
  const resim = async ad => { if (RESIM) await page.screenshot({ path: join(RESIM, ad + ".png") }); };
  return { ctx, page, kay, birak, dur, menu, rota, git, dugme, resim };
}

async function telefon(ad, viewport){
  const { ctx, page, kay, birak, dur, menu, rota, git, dugme, resim } = await ac(viewport, x.no), W = viewport.width, Y = 420;
  await page.waitForFunction(() => document.querySelector(".hm-lunch-list, .hm-lunch-meta"), null, { timeout: 30000 }); await dur();
  const b = (n, v, w) => bak(`${ad} ${n}`, v, w);
  // ana ekran: menü aç / kapat
  await kay(W - 30, Y, W - 200, Y + 10); b("ana: sağdan sola menüyü açar", await menu(), true);
  await kay(W * .3, Y, W * .3 + 170, Y); b("menü sağa kapanır", await menu(), false); b("menü kapanınca sayfa değişmez", await rota(), "ana");
  await kay(W - 30, Y, W - 55, Y, { ms: 40 }); b("kısa hareket menüyü açmaz", await menu(), false);
  b("yarım bırakılınca perde kalkar", await page.evaluate(() => document.getElementById("drawerScrim").hidden), true);
  await kay(W - 30, Y, W - 40, Y - 200); b("dikey kaydırma menüyü açmaz", await menu(), false);
  b("dikey kaydırma sayfayı kaydırır", await page.evaluate(() => scrollY > 50), true);
  await page.evaluate(() => scrollTo(0, 0)); await dur();
  await kay(W * .5, Y, W * .5 - 150, Y); b("ortadan kaydırma menüyü açmaz", await menu(), false);
  await kay(30, Y, 200, Y); b("ana ekranda sola dönüş yok", await rota(), "ana");
  await kay(W - 30, Y, W - 190, Y, { birak: false }); await resim(`${ad}-menu-acilirken`); await birak(); b("yavaş açılış", await menu(), true);
  await kay(W * .3, Y, W * .3 + 25, Y, { ms: 40 }); b("menü kısa hareketle kapanmaz", await menu(), true);
  await kay(W * .5, Y + 100, W * .5, Y - 100); b("menü içinde dikey kaydırma kapatmaz", await menu(), true);
  await kay(8, Y, 180, Y); b("menü dışından (perdeden) de kapanır", await menu(), false);
  // sekmeler
  for (const r of ["program", "notlar", "hava", "yemek", "ezan", "sayac", "sayac/gorunum", "hakkinda", "kilavuz", "yasal", "iletisim", "bildir"]){
    await git(r); if (r.startsWith("sayac")) await dur(1500);
    // yana kayan listeye denk gelmeyen bir yükseklik
    const y = await page.evaluate(([x, W]) => { const cerceve = document.querySelector("#tmHost iframe"), sayac = document.body.dataset.route === "sayac";
      const uygun = (x, y) => { let e = document.elementFromPoint(x, y); if (e === cerceve && sayac){ const r = cerceve.getBoundingClientRect(); e = cerceve.contentDocument.elementFromPoint(x - r.left, y - r.top); }
        for (; e && e.parentElement; e = e.parentElement){ const c = e.ownerDocument.defaultView.getComputedStyle(e); if (e.matches("input,textarea,select") || c.touchAction === "none" || (/auto|scroll/.test(c.overflowX) && e.scrollWidth > e.clientWidth + 2)) return false; } return true; };
      for (let y = sayac ? 330 : 300; y < innerHeight - 100; y += 10) if (uygun(x, y) && uygun(W - x, y)) return y; return 0; }, [40, W]);
    if (!y){ hatalar.push({ ad: `${ad} ${r}: denenecek yer yok` }); continue; }
    await kay(W - 40, y, W - 210, y); b(`${r}: menü açılır`, await menu(), true);
    await kay(W * .4, Y, W * .4 + 170, Y); b(`${r}: menü kapanır`, await menu(), false); b(`${r}: sekme aynı`, await rota(), r.split("/")[0]);
    if (r === "program"){ await kay(40, y, 150, y, { birak: false }); await resim(`${ad}-ana-donus`); await birak(); }
    else await kay(40, y, 210, y);
    b(`${r}: ana ekrana döner`, await rota(), "ana"); b(`${r}: adres temiz`, await page.evaluate(() => location.hash), "");
  }
  // sekmeden sekmeye geçip telefonun geri hareketi
  await git("program"); await git("notlar"); await git("yemek"); await page.evaluate(() => history.back()); await dur(); b("geri hareketi ana ekrana döner", await rota(), "ana");
  // yana kayan liste ve harita
  await git("program"); await page.evaluate(() => { const d = document.createElement("div"); d.id = "dn"; d.style.cssText = "position:fixed;left:0;right:0;top:300px;height:80px;overflow-x:auto;z-index:20"; d.innerHTML = "<p style='width:2000px'>a</p>"; document.querySelector(".wrap").appendChild(d); });
  await kay(40, 340, 210, 340); b("yana kayan liste ana ekrana döndürmez", await rota(), "program");
  await kay(W - 40, 340, W - 210, 340); b("yana kayan liste menüyü açmaz", await menu(), false);
  await page.evaluate(() => document.getElementById("dn").remove());
  // yukarı çık düğmesi
  b("düğme baştayken gizli", await page.evaluate(() => { scrollTo(0, 0); return getComputedStyle(document.getElementById("yukari")).visibility; }), "hidden");
  await git("kilavuz"); await page.evaluate(() => { document.querySelectorAll("#infoView details").forEach(d => { d.open = true; }); scrollTo(0, 900); }); await dur(); b("düğme aşağıda görünür", await dugme(), true); await resim(`${ad}-yukari`);
  b("düğme dokunulabilir", await page.evaluate(() => { const r = document.getElementById("yukari").getBoundingClientRect(); return !!document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2).closest("#yukari"); }), true);
  await page.tap("#yukari"); await dur(1500); b("düğme başa çıkarır", await page.evaluate(() => scrollY), 0); b("düğme başta gizlenir", await dugme(), false);
  for (const r of ["sayac/gorunum", "sayac/ayar"]){
    await git(r); await dur(1200); const cer = await page.evaluate(() => { const w = document.querySelector("#tmHost iframe").contentWindow; w.scrollTo(0, 9999); return w.scrollY; }); await dur();
    b(`${r}: çerçeve kayınca düğme`, await dugme(), cer > 300 || await page.evaluate(() => scrollY > 300));
    if (cer > 300){ await resim(`${ad}-${r.replace("/", "-")}`); await page.tap("#yukari"); await dur(1500); b(`${r}: başa çıkar`, await page.evaluate(() => document.querySelector("#tmHost iframe").contentWindow.scrollY), 0); }
  }
  await ctx.close();
}
async function giris(){
  let o = await ac({ width: 390, height: 844 }, "", "?giris"); await o.dur(800);
  await o.kay(360, 420, 190, 420); bak("giriş sayfasında menü açılmaz", await o.menu(), false); await o.ctx.close();
  o = await ac({ width: 390, height: 844 }, "", "tanitim/"); await o.dur(800); bak("tanıtım başta düğmesiz", await o.dugme(), false);
  await o.page.evaluate(() => scrollTo({ top: 3000, behavior: "instant" })); await o.dur(); bak("tanıtım düğmesi", await o.dugme(), true); await o.resim("tanitim-yukari");
  await o.page.tap("#yukari"); await o.dur(2500); bak("tanıtım başa çıkar", await o.page.evaluate(() => scrollY), 0); await o.ctx.close();
}
await Promise.all([telefon("telefon", { width: 384, height: 832 }), telefon("küçük", { width: 360, height: 640 }), giris()]);
await browser.close(); srv.close(); rmSync(dir, { recursive: true, force: true });
console.log(JSON.stringify({ kontrol, hata: hatalar.length }));
for (const h of hatalar.slice(0, 40)) console.log(JSON.stringify(h));
process.exit(hatalar.length ? 1 : 0);
