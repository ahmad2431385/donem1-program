// POST /api/bildir → "Hata bildir · öneride bulun" formu (multipart/form-data)
// Kaydı D1'e (BILDIRIM) yazar, ekran görüntülerini de aynı veritabanında tutar ve
// hemsefer-posta Worker'ı (POSTA) üzerinden geliştiriciye e-posta olarak yollar.
// Spam koruması: Cloudflare Turnstile + gizli tuzak alanı + aynı bağlantıdan saatte en çok 5 gönderim.
import { json, yabanci, eski } from "../../sunucu/ortak.js";

const TURLER = {
  hata: { ad: "Hata", konular: ["Ders programı", "Sınav ve not hesaplama", "Giriş ya da sayfa açılmıyor", "Görünüm bozuk", "Yemek, ezan, hava, harita", "Yemek, hava, harita" /* eski sayfası açık kalanlar */, "StudyHemsefer", "Diğer"] },
  oneri: { ad: "Öneri", konular: ["Yeni özellik", "Mevcut bir özelliğin geliştirilmesi", "Tasarım ve kullanım kolaylığı", "Yeni bilgi ya da içerik", "Diğer"] },
  diger: { ad: "Diğer", konular: ["Soru", "Teşekkür", "Diğer"] },
};
const DONEMLER = [1, 2, 3, 4, 5, 6].flatMap(n => [`Türkçe Tıp ${n}`, `İngilizce Tıp ${n}`]);
const GORSEL_TIP = /^image\/(jpeg|png|webp)$/;
const GORSEL_EN_COK = 1_500_000;   // tarayıcı küçültür (≈200–400 KB); D1 satır sınırı 2 MB
const SAATLIK = 5;

const metin = (v, en) => String(v ?? "").replace(/\r\n?/g, "\n").replace(/[\u0000-\u0008\u000b\u000c\u000e-\u001f\u007f]/g, "").trim().slice(0, en);
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const EPOSTA = /^[^\s@<>()",;:]+@[^\s@<>()",;:]+\.[a-z]{2,}$/i;

async function karma(tuz, s) {
  const b = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(tuz + "|" + s));
  return [...new Uint8Array(b)].slice(0, 16).map(x => x.toString(16).padStart(2, "0")).join("");
}
function b64(buf) {
  const u = new Uint8Array(buf); let s = "";
  for (let i = 0; i < u.length; i += 0x8000) s += String.fromCharCode.apply(null, u.subarray(i, i + 0x8000));
  return btoa(s);
}

export async function onRequestPost({ request, env, waitUntil }) {
  if (eski(request)) return json({ hata: "bulunamadı" }, 404);
  if (yabanci(request)) return json({ hata: "izin yok" }, 403);
  if (!env.BILDIRIM) return json({ hata: "Form şu an kullanılamıyor." }, 503);
  if (+(request.headers.get("content-length") || 0) > 6_000_000) return json({ hata: "Gönderim çok büyük." }, 413);

  let f;
  try { f = await request.formData(); } catch (e) { return json({ hata: "Form okunamadı." }, 400); }

  // tuzak alan: insanlar görmez, botlar doldurur → sessizce "alındı" denir, kaydedilmez
  if (metin(f.get("web"), 200)) return json({ ok: true, no: "HS-0" });

  const tur = metin(f.get("tur"), 10), T = TURLER[tur];
  const konu = metin(f.get("konu"), 60), baslik = metin(f.get("baslik"), 80), aciklama = metin(f.get("metin"), 2000);
  if (!T) return json({ hata: "Lütfen bildirim türünü seçin." }, 400);
  if (!T.konular.includes(konu)) return json({ hata: "Lütfen bir konu seçin." }, 400);
  if (baslik.length < 3) return json({ hata: "Lütfen bir başlık yazın." }, 400);
  if (aciklama.length < 10) return json({ hata: "Açıklama en az 10 karakter olmalı." }, 400);

  const ad = metin(f.get("ad"), 80) || null;
  const donem = DONEMLER.includes(metin(f.get("donem"), 20)) ? metin(f.get("donem"), 20) : null;
  const numara = (metin(f.get("numara"), 20).match(/^\d{4,12}$/) || [null])[0];
  const ulasim = metin(f.get("ulasim"), 120) || null;

  let baglam = {};
  try { const b = JSON.parse(metin(f.get("baglam"), 2000) || "{}"); for (const k of ["sayfa", "program", "cihaz", "tarayici", "ekran", "tema"]) if (b[k]) baglam[k] = metin(b[k], 120);
    const g = metin(b.girisNo, 20); if (/^\d{4,12}$/.test(g)) baglam.girisNo = g; } catch (e) {}
  baglam.ua = metin(request.headers.get("user-agent"), 300);

  const gorseller = [];
  for (const g of f.getAll("gorsel").slice(0, 3)) {
    if (!g || typeof g === "string" || !g.size) continue;
    if (!GORSEL_TIP.test(g.type) || g.size > GORSEL_EN_COK) return json({ hata: "Görsel çok büyük ya da desteklenmeyen biçimde." }, 400);
    gorseller.push({ tip: g.type, veri: await g.arrayBuffer() });
  }

  // Turnstile doğrulaması
  const ip = request.headers.get("cf-connecting-ip") || "";
  if (env.TURNSTILE_GIZLI) {
    const v = new FormData();
    v.append("secret", env.TURNSTILE_GIZLI); v.append("response", metin(f.get("cf-turnstile-response"), 4096)); if (ip) v.append("remoteip", ip);
    let ok = false;
    try { ok = (await (await fetch("https://challenges.cloudflare.com/turnstile/v0/siteverify", { method: "POST", body: v })).json()).success === true; } catch (e) {}
    if (!ok) return json({ hata: "Güvenlik doğrulaması tamamlanamadı. Sayfayı yenileyip tekrar deneyin.", dogrulama: true }, 400);
  }

  const db = env.BILDIRIM;
  const ipk = await karma(env.KARMA_TUZ || "hemsefer", ip);
  const son = await db.prepare("SELECT COUNT(*) AS n FROM bildirim WHERE ip_karma = ? AND zaman > strftime('%Y-%m-%dT%H:%M:%SZ','now','-1 hour')").bind(ipk).first();
  if (son && son.n >= SAATLIK) return json({ hata: "Kısa sürede çok fazla bildirim gönderildi. Lütfen biraz sonra tekrar deneyin." }, 429);

  const kayit = await db.prepare("INSERT INTO bildirim (tur, konu, baslik, metin, ad, donem, numara, ulasim, baglam, ip_karma) VALUES (?,?,?,?,?,?,?,?,?,?) RETURNING id, zaman")
    .bind(tur, konu, baslik, aciklama, ad, donem, numara, ulasim, JSON.stringify(baglam), ipk).first();
  const id = kayit.id, no = "HS-" + String(id).padStart(4, "0");
  if (gorseller.length) await db.batch(gorseller.map(g => db.prepare("INSERT INTO gorsel (bildirim_id, tip, veri) VALUES (?,?,?)").bind(id, g.tip, g.veri)));

  const isler = [
    // saklama süresi: görseller 6 ay, kayıtlar 1 yıl
    db.batch([
      db.prepare("DELETE FROM gorsel WHERE bildirim_id IN (SELECT id FROM bildirim WHERE zaman < strftime('%Y-%m-%dT%H:%M:%SZ','now','-180 days'))"),
      db.prepare("DELETE FROM bildirim WHERE zaman < strftime('%Y-%m-%dT%H:%M:%SZ','now','-365 days')"),
    ]).catch(() => {}),
  ];
  if (env.POSTA) isler.push(postala(env, { no, tur: T.ad, konu, baslik, aciklama, ad, donem, numara, ulasim, baglam, zaman: kayit.zaman, gorseller, site: new URL(request.url).origin })
    .then(s => db.prepare("UPDATE bildirim SET posta = ? WHERE id = ?").bind(s, id).run()).catch(() => {}));
  waitUntil(Promise.all(isler));

  return json({ ok: true, no });
}

async function postala(env, b) {
  const saat = new Date(b.zaman).toLocaleString("tr-TR", { timeZone: "Europe/Istanbul", dateStyle: "long", timeStyle: "short" });
  const kisi = [["Ad soyad", b.ad], ["Dönem", b.donem], ["Öğrenci no", b.numara], ["Ulaşım", b.ulasim]].filter(x => x[1]);
  const tek = [["Giriş yapılan numara", b.baglam.girisNo || "Giriş yapılmamış"], ["Geldiği sayfa", b.baglam.sayfa], ["Programı", b.baglam.program], ["Cihaz", [b.baglam.cihaz, b.baglam.tarayici].filter(Boolean).join(", ")], ["Ekran", b.baglam.ekran], ["Tema", b.baglam.tema], ["Tarayıcı kimliği", b.baglam.ua]].filter(x => x[1]);
  const satir = l => l.map(([k, v]) => `${k}: ${v}`).join("\n");
  const text = [
    `${b.no} · ${b.tur} · ${b.konu}`, saat, "", b.baslik, "", b.aciklama, "",
    "Kişi bilgileri", kisi.length ? satir(kisi) : "İsimsiz gönderildi.", "",
    "Teknik bilgiler", satir(tek), "",
    b.gorseller.length ? `${b.gorseller.length} ekran görüntüsü ekte.` : "Ekran görüntüsü yok.",
    `Tüm bildirimler: ${b.site}/yonetim/`,
  ].join("\n");
  const tablo = l => `<table style="border-collapse:collapse;font-size:14px">${l.map(([k, v]) => `<tr><td style="padding:3px 14px 3px 0;color:#5d6b66;vertical-align:top;white-space:nowrap">${esc(k)}</td><td style="padding:3px 0">${esc(v)}</td></tr>`).join("")}</table>`;
  const renk = b.tur === "Hata" ? "#b42318" : b.tur === "Öneri" ? "#0b6b55" : "#5d6b66";
  const html = `<div style="font-family:-apple-system,Segoe UI,Roboto,sans-serif;color:#14221d;max-width:640px">
<p style="margin:0 0 6px;font-size:13px;color:#5d6b66"><b style="color:${renk}">${esc(b.tur)}</b> · ${esc(b.konu)} · ${esc(b.no)} · ${esc(saat)}</p>
<h2 style="margin:0 0 12px;font-size:20px">${esc(b.baslik)}</h2>
<div style="white-space:pre-wrap;font-size:15px;line-height:1.55;padding:12px 14px;background:#f3f5f4;border-radius:8px">${esc(b.aciklama)}</div>
<h3 style="margin:20px 0 6px;font-size:14px">Kişi bilgileri</h3>${kisi.length ? tablo(kisi) : '<p style="margin:0;font-size:14px;color:#5d6b66">İsimsiz gönderildi.</p>'}
<h3 style="margin:20px 0 6px;font-size:14px">Teknik bilgiler</h3>${tablo(tek)}
<p style="margin:20px 0 0;font-size:13px;color:#5d6b66">${b.gorseller.length ? `${b.gorseller.length} ekran görüntüsü ekte.` : "Ekran görüntüsü yok."} <a href="${esc(b.site)}/yonetim/" style="color:#0b6b55">Tüm bildirimler</a></p></div>`;
  const uzanti = t => t === "image/png" ? "png" : t === "image/webp" ? "webp" : "jpg";
  const r = await env.POSTA.fetch("https://posta.hemsefer/", {
    method: "POST", headers: { "content-type": "application/json" },
    body: JSON.stringify({
      konu: `[${b.tur}] ${b.konu}: ${b.baslik} (${b.no}${b.baglam.girisNo ? " · " + b.baglam.girisNo : ""})`, text, html,
      yanit: b.ulasim && EPOSTA.test(b.ulasim) ? b.ulasim : undefined,
      ekler: b.gorseller.map((g, i) => ({ ad: `${b.no}-gorsel-${i + 1}.${uzanti(g.tip)}`, tip: g.tip, veri: b64(g.veri) })),
    }),
  });
  const s = await r.json().catch(() => ({}));
  return s.ok ? "gonderildi" : "hata: " + String(s.hata || r.status).slice(0, 200);
}
