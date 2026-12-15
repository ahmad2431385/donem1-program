// Bildirimleri okuma ekranının (/yonetim/) sunucu tarafı. Her istek "x-yonetim" başlığında YONETIM_SIFRE ister.
//   GET  /api/yonetim/liste?durum=yeni|okundu|cozuldu&tur=hata|oneri|diger  → son 200 kayıt
//   GET  /api/yonetim/gorsel/<id>                                         → ekran görüntüsü
//   POST /api/yonetim/durum   {id, durum}                                  → durumu değiştirir
import { json, yabanci, eski } from "../../../sunucu/ortak.js";
import { sinir } from "../../../sunucu/sinir.js";

const DURUMLAR = ["yeni", "okundu", "cozuldu"];

async function yetkili(request, env) {
  const s = env.YONETIM_SIFRE, g = request.headers.get("x-yonetim") || "";
  if (!s || !g) return false;
  const a = new TextEncoder().encode(s), b = new TextEncoder().encode(g);
  if (a.length !== b.length) return false;
  return crypto.subtle.timingSafeEqual(a, b);
}

export async function onRequest({ request, env, params }) {
  if (eski(request)) return json({ hata: "bulunamadı" }, 404);
  if (yabanci(request)) return json({ hata: "izin yok" }, 403);
  if (!env.BILDIRIM) return json({ hata: "veritabanı bağlı değil" }, 503);
  const sn = await sinir(env, request, "yonetim");
  if (sn.dolu) return json({ hata: "çok fazla deneme" }, 429);
  if (!(await yetkili(request, env))) { await sn.hatali(); await new Promise(r => setTimeout(r, 800)); return json({ hata: "şifre yanlış" }, 401); }
  const yol = [].concat(params.yol || []), db = env.BILDIRIM, u = new URL(request.url);

  if (request.method === "GET" && yol[0] === "liste") {
    const k = [], v = [];
    if (DURUMLAR.includes(u.searchParams.get("durum"))) { k.push("durum = ?"); v.push(u.searchParams.get("durum")); }
    if (["hata", "oneri", "diger"].includes(u.searchParams.get("tur"))) { k.push("tur = ?"); v.push(u.searchParams.get("tur")); }
    const { results } = await db.prepare(`SELECT b.id, b.zaman, b.tur, b.konu, b.baslik, b.metin, b.ad, b.donem, b.numara, b.ulasim, b.baglam, b.durum, b.posta,
      (SELECT group_concat(g.id) FROM gorsel g WHERE g.bildirim_id = b.id) AS gorseller
      FROM bildirim b ${k.length ? "WHERE " + k.join(" AND ") : ""} ORDER BY b.id DESC LIMIT 200`).bind(...v).all();
    const say = await db.prepare("SELECT durum, COUNT(*) AS n FROM bildirim GROUP BY durum").all();
    return json({ kayitlar: results, sayilar: Object.fromEntries(say.results.map(r => [r.durum, r.n])) });
  }
  if (request.method === "GET" && yol[0] === "gorsel" && /^\d+$/.test(yol[1] || "")) {
    const g = await db.prepare("SELECT tip, veri FROM gorsel WHERE id = ?").bind(+yol[1]).first();
    if (!g) return json({ hata: "yok" }, 404);
    return new Response(new Uint8Array(g.veri), { headers: { "content-type": g.tip, "cache-control": "private, no-store", "x-content-type-options": "nosniff" } });
  }
  if (request.method === "POST" && yol[0] === "durum") {
    let b; try { b = await request.json(); } catch (e) { return json({ hata: "geçersiz" }, 400); }
    if (!Number.isInteger(b.id) || !DURUMLAR.includes(b.durum)) return json({ hata: "geçersiz" }, 400);
    await db.prepare("UPDATE bildirim SET durum = ? WHERE id = ?").bind(b.durum, b.id).run();
    return json({ ok: true });
  }
  return json({ hata: "bulunamadı" }, 404);
}
