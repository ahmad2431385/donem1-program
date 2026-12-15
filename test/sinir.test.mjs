// Hatalı deneme sınırı (sunucu/sinir.js ve onu kullanan uçlar). Kullanım: node --test test/sinir.test.mjs   (Node 24+)
import test from "node:test";
import assert from "node:assert/strict";
import { DatabaseSync } from "node:sqlite";
import { mkdtempSync, cpSync, writeFileSync, rmSync } from "node:fs";
import { join } from "node:path";
import { tmpdir } from "node:os";
import { pathToFileURL } from "node:url";

// sunucu/veri.js yayın sırasında üretilir: geçici kopyada sahtesi konur
const dir = mkdtempSync(join(tmpdir(), "hs-sinir-"));
for (const k of ["functions", "sunucu"]) cpSync(k, join(dir, k), { recursive: true });
writeFileSync(join(dir, "sunucu/veri.js"), 'export const VERI = "/_d/x";');
writeFileSync(join(dir, "package.json"), '{"type":"module"}');
test.after(() => rmSync(dir, { recursive: true, force: true }));
const al = y => import(pathToFileURL(join(dir, y)));
const { onRequestGet: ogrenci } = await al("functions/api/ogrenci.js");
const { onRequestGet: donem } = await al("functions/api/donem/[n].js");
const { onRequest: yonetim } = await al("functions/api/yonetim/[[yol]].js");
const { SINIR } = await al("sunucu/sinir.js");
crypto.subtle.timingSafeEqual ??= (a, b) => Buffer.compare(a, b) === 0;   // yalnız Cloudflare'de var

const VAR = "a".repeat(24), YOK = "b".repeat(24);
function d1() {   // D1'in kullanılan kısmı, gerçek SQLite üzerinde
  const db = new DatabaseSync(":memory:");
  const prepare = (sql, v = []) => ({ bind: (...x) => prepare(sql, x), first: async () => db.prepare(sql).get(...v) ?? null, run: () => db.prepare(sql).run(...v) });
  return { db, prepare, batch: async l => l.map(s => s.run()) };
}
const ASSETS = { fetch: async r => { const p = new URL(r.url).pathname; return p.endsWith(`k/${VAR}.json`) ? new Response('{"1":["A"]}') : p.endsWith("data.json") ? new Response("{}") : new Response("", { status: 404 }); } };
const istek = (h, ip = "1.2.3.4", ek = {}) => new Request(`https://hemsefer.com/api/x?h=${h}`, { headers: { "cf-connecting-ip": ip, ...ek } });

test("giriş: sınıra kadar 404, sonra 429; başka bağlantı etkilenmez; süre dolunca açılır", async () => {
  const env = { ASSETS, BILDIRIM: d1() };
  for (let i = 0; i < SINIR.giris.enCok; i++) assert.equal((await ogrenci({ request: istek(YOK), env })).status, 404);
  assert.equal((await ogrenci({ request: istek(YOK), env })).status, 429);
  assert.equal((await ogrenci({ request: istek(VAR), env })).status, 429);
  assert.equal((await donem({ request: istek(VAR), env, params: { n: "1" } })).status, 429);
  assert.equal((await ogrenci({ request: istek(VAR, "5.6.7.8"), env })).status, 200);
  env.BILDIRIM.db.exec(`UPDATE deneme SET bas = bas - ${SINIR.giris.dakika * 60 + 1}`);
  assert.equal((await ogrenci({ request: istek(VAR), env })).status, 200);
  await ogrenci({ request: istek(YOK), env });
  assert.equal(env.BILDIRIM.db.prepare("SELECT n FROM deneme").get().n, 1);
});
test("giriş: doğru numaralar sayılmaz, IP saklanmaz", async () => {
  const env = { ASSETS, BILDIRIM: d1() };
  for (let i = 0; i < SINIR.giris.enCok + 5; i++) assert.equal((await ogrenci({ request: istek(VAR), env })).status, 200);
  await ogrenci({ request: istek(YOK), env });
  const r = env.BILDIRIM.db.prepare("SELECT * FROM deneme").all();
  assert.equal(r.length, 1); assert.equal(r[0].n, 1); assert.ok(!JSON.stringify(r).includes("1.2.3.4"));
});
test("giriş: veritabanı yoksa ya da bozuksa çalışır", async () => {
  const bozuk = { prepare() { throw new Error("d1"); }, batch() { throw new Error("d1"); } };
  for (const BILDIRIM of [undefined, bozuk]) {
    assert.equal((await ogrenci({ request: istek(VAR), env: { ASSETS, BILDIRIM } })).status, 200);
    assert.equal((await ogrenci({ request: istek(YOK), env: { ASSETS, BILDIRIM } })).status, 404);
  }
});
test("yönetim: sınır dolunca doğru şifre de bekler, giriş sınırından ayrıdır", async t => {
  t.mock.timers.enable({ apis: ["setTimeout"] });
  const env = { ASSETS, BILDIRIM: d1(), YONETIM_SIFRE: "dogru" };
  const dene = async s => { const p = yonetim({ request: istek("", "1.2.3.4", { "x-yonetim": s }), env, params: { yol: ["yok"] } }); let bitti = false; p.finally(() => { bitti = true; }); while (!bitti) { t.mock.timers.tick(800); await new Promise(r => setImmediate(r)); } return (await p).status; };
  assert.equal(await dene("dogru"), 404);   // yetkili, ama böyle bir yol yok
  for (let i = 0; i < SINIR.yonetim.enCok; i++) assert.equal(await dene("yanlis"), 401);
  assert.equal(await dene("dogru"), 429);
  assert.equal((await ogrenci({ request: istek(VAR), env })).status, 200);
});
