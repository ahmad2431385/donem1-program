// GET /api/donem/<n>?h=<karma> → dönem programı; yalnız o dönemde kaydı olan öğrenciye verilir
// n: "1"…"6" Türkçe Tıp, "i1"…"i6" İngilizce Tıp
import { json, yabanci, kasa, KARMA, eski } from "../../../sunucu/ortak.js";
import { sinir } from "../../../sunucu/sinir.js";

export async function onRequestGet({ request, env, params }) {
  if (eski(request)) return json({ hata: "bulunamadı" }, 404);
  if (yabanci(request)) return json({ hata: "izin yok" }, 403);
  const n = String(params.n || "");
  if (!/^i?[1-6]$/.test(n)) return json({ hata: "geçersiz" }, 400);
  const h = new URL(request.url).searchParams.get("h") || "";
  if (!KARMA.test(h)) return json({ hata: "geçersiz" }, 400);
  const sn = await sinir(env, request, "giris");
  if (sn.dolu) return json({ hata: "çok fazla deneme" }, 429);
  const k = await kasa(env, request, "k/" + h + ".json");
  if (!k.ok) {
    const d = await kasa(env, request, "data.json");
    if (!d.ok) return json({ hata: "geçici" }, 503);
    await sn.hatali();
    return json({ hata: "yok" }, 404);
  }
  const rec = await k.json();
  if (!(n in rec)) return json({ hata: "izin yok" }, 403);
  const d = await kasa(env, request, n === "1" ? "data.json" : n[0] === "i" ? `${n}.json` : `d${n}.json`);
  if (!d.ok) return json({ hata: "kapalı" }, 404);
  return new Response(d.body, { headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store", "x-robots-tag": "noindex" } });
}
