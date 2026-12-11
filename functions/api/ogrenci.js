// GET /api/ogrenci?h=<karma> → o öğrencinin dönem kayıtları ({"2": [...etiketler]}; İngilizce Tıp "i2") ya da 404
import { json, yabanci, kasa, KARMA, eski } from "../../sunucu/ortak.js";

export async function onRequestGet({ request, env }) {
  if (eski(request)) return json({ hata: "bulunamadı" }, 404);
  if (yabanci(request)) return json({ hata: "izin yok" }, 403);
  const h = new URL(request.url).searchParams.get("h") || "";
  if (!KARMA.test(h)) return json({ hata: "geçersiz" }, 400);
  const r = await kasa(env, request, "k/" + h + ".json");
  if (!r.ok) {
    // kayıt yoksa: kasanın kendisi okunabiliyor mu? (okunamıyorsa sorun numarada değil, yayındadır: 503)
    const d = await kasa(env, request, "data.json");
    return d.ok ? json({ hata: "yok" }, 404) : json({ hata: "geçici" }, 503);
  }
  return json(await r.text());
}
