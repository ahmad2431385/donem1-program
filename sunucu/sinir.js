// Hatalı deneme sınırı: aynı bağlantıdan kısa sürede çok sayıda yanlış numara ya da şifre denenmesini yavaşlatır.
// Yalnız başarısız denemeler sayılır. IP'nin kendisi değil, tuzlu özeti tutulur; bir günden eskiler sonraki yazımda silinir.
// Veritabanı (BILDIRIM) yoksa ya da hata verirse sınır uygulanmaz: öğrencinin girişi buna bağlı kalmaz.
// Fakülte ağında çok kişi aynı IP'den çıkar; giriş sınırı bu yüzden geniştir.
export const SINIR = { giris: { enCok: 60, dakika: 10 }, yonetim: { enCok: 10, dakika: 15 } };

const TABLO = "CREATE TABLE IF NOT EXISTS deneme (anahtar TEXT PRIMARY KEY, bas INTEGER NOT NULL, n INTEGER NOT NULL)";

export async function sinir(env, request, ad) {
  const { enCok, dakika } = SINIR[ad], db = env.BILDIRIM, ip = request.headers.get("cf-connecting-ip");
  if (!db || !ip) return { dolu: false, hatali: async () => {} };
  const ozet = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(`${env.KARMA_TUZ || "hemsefer"}|deneme|${ip}`));
  const anahtar = ad + ":" + [...new Uint8Array(ozet)].slice(0, 16).map(x => x.toString(16).padStart(2, "0")).join("");
  const simdi = Math.floor(Date.now() / 1000), esik = simdi - dakika * 60;
  let dolu = false;
  try {
    const r = await db.prepare("SELECT n FROM deneme WHERE anahtar = ? AND bas > ?").bind(anahtar, esik).first();
    dolu = !!r && r.n >= enCok;
  } catch (e) { /* tablo henüz yok: ilk hatalı denemede oluşur */ }
  return {
    dolu,
    async hatali() {
      try {
        await db.batch([
          db.prepare(TABLO),
          db.prepare("DELETE FROM deneme WHERE bas < ?").bind(simdi - 86400),
          db.prepare(`INSERT INTO deneme (anahtar, bas, n) VALUES (?1, ?2, 1) ON CONFLICT(anahtar) DO UPDATE SET
            n = CASE WHEN bas > ?3 THEN n + 1 ELSE 1 END, bas = CASE WHEN bas > ?3 THEN bas ELSE ?2 END`).bind(anahtar, simdi, esik),
        ]);
      } catch (e) { /* sayılamadı: istek yine yanıtlanır */ }
    },
  };
}
