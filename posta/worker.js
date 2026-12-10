// hemsefer-posta: yalnız Hemsefer'in sunucu fonksiyonlarından (Pages "POSTA" hizmet bağlaması) çağrılır,
// internete açık bir adresi yoktur. Bildirim formundan gelen kayıtları geliştiriciye e-posta olarak yollar.
// Alıcı, Cloudflare'deki send_email bağlamasında sabittir (destination_address); başka adrese gönderemez.
// görsel, sunucu fonksiyonundan base64 metin olarak gelir; e-postaya ikili (bayt) olarak eklenir
// (metin olarak verilince e-posta istemcileri dosyayı açamıyordu)
const ikili = b64 => Uint8Array.from(atob(String(b64 || "")), c => c.charCodeAt(0));

export default {
  async fetch(request, env) {
    if (request.method !== "POST") return new Response("yok", { status: 404 });
    let m;
    try { m = await request.json(); } catch (e) { return Response.json({ ok: false, hata: "geçersiz" }, { status: 400 }); }
    try {
      const r = await env.EPOSTA.send({
        to: env.ALICI,
        from: { email: "bildirim@posta.hemsefer.com", name: "Hemsefer bildirim" },
        ...(m.yanit ? { replyTo: m.yanit } : {}),
        subject: String(m.konu || "Hemsefer bildirimi").slice(0, 200),
        text: String(m.text || ""),
        html: String(m.html || ""),
        attachments: (m.ekler || []).slice(0, 3).map((e, i) => ({
          content: ikili(e.veri), filename: e.ad || `gorsel-${i + 1}.jpg`, type: e.tip || "image/jpeg", disposition: "attachment",
        })),
      });
      return Response.json({ ok: true, id: r.messageId });
    } catch (e) {
      return Response.json({ ok: false, hata: String((e && e.code) || "") + " " + String((e && e.message) || e) }, { status: 502 });
    }
  },
};
