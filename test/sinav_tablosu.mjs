// Sınav·Not tarih tablosu denetimi (tarayıcı gerekmez; GitHub Actions'ta her güncellemede çalışabilir).
//
// Dönem 1–3'ün vize, final, uygulama ve bütünleme tarihleri index.html'de elle yazılı bir tablodadır (SD_TR, SD_EN).
// Fakülte ders programında bir sınavın gününü değiştirirse Program sekmesi otomatik güncellenir ama bu tablo eski kalır.
// Bu betik tablodaki her tarihi, aynı dönemin derlenmiş programındaki sınav satırlarıyla karşılaştırır:
//   - tabloda yazan bir gün programda sınav günü değilse  -> UYUŞMAZLIK (tablo eskimiş olabilir)
//   - programda bugünden sonra bir sınav günü var ama tabloda hiç geçmiyorsa -> UYUŞMAZLIK (yeni sınav eklenmiş olabilir)
// Kullanım: node test/sinav_tablosu.mjs [--site .] [--veri .] [--bugun 2026-12-10] [--json out/sinav_tablosu.json]
// Çıkış kodu: 0 tutarlı, 1 uyuşmazlık var, 2 betik tabloyu okuyamadı.
import { readFileSync, writeFileSync, existsSync } from "node:fs";
import { join } from "node:path";
import vm from "node:vm";

const arg = (k, v) => { const i = process.argv.indexOf("--" + k); return i > 0 ? process.argv[i + 1] : v; };
const SITE = arg("site", "."), VERI = arg("veri", "."), JSONOUT = arg("json", null);
const BUGUN = arg("bugun", new Intl.DateTimeFormat("en-CA", { timeZone: "Europe/Istanbul" }).format(new Date()));

// bilinçli istisnalar: tabloda yazan ama programda "sınav" satırı olmayan günler (gerekçesiyle)
const ISTISNA = {
  // Dönem 1 Tıbba Merhaba: uygulamalar her grubun kendi uygulama gününde değerlendirildi (2–12 Eki), sınav satırı yok
  "tr1:2026-10-02": 1, "tr1:2026-10-12": 1, "en1:2026-10-02": 1, "en1:2026-10-12": 1,
};

let html;
try { html = readFileSync(join(SITE, "index.html"), "utf8"); } catch (e) { console.log("HATA: index.html okunamadı"); process.exit(2); }
const kes = (bas, son) => { const i = html.indexOf(bas), j = html.indexOf(son, i); if (i < 0 || j < 0) throw new Error("bölüm bulunamadı: " + bas); return html.slice(i, j); };
let SD_TR, SD_EN;
try {
  const kod = kes("const AY = [", "// Dönem 4–5: ders → dilim") + "\n" + kes("const SD_EN = {1:{}, 2:{}, 3:{}};", "// Dönem 4–5: dilim adları İngilizce")
    + "\n;globalThis.__SD = {SD_TR, SD_EN};";
  const ctx = { globalThis: {} }; ctx.globalThis = ctx;
  vm.runInNewContext(kod, ctx, { timeout: 2000 });
  ({ SD_TR, SD_EN } = ctx.__SD);
} catch (e) { console.log("HATA: Sınav·Not tablosu okunamadı (index.html'in yapısı değişmiş olabilir): " + e.message); process.exit(2); }

const AY = { Oca: 1, Şub: 2, Mar: 3, Nis: 4, May: 5, Haz: 6, Tem: 7, Ağu: 8, Eyl: 9, Eki: 10, Kas: 11, Ara: 12 };
const iso = (d, m) => `${m >= 8 ? 2026 : 2027}-${String(m).padStart(2, "0")}-${String(d).padStart(2, "0")}`;
// "19 Eki", "8–9 Haz" (iki uç), "10–22 Ara" (yalnız uçlar: aradaki günler grup grup dağılmış olabilir)
// aralik=true: aralığın içindeki günler de (programdaki bir sınavın tabloda "kapsanıp kapsanmadığı" için)
function tarihler(s, aralik = false){
  const out = [];
  for (const m of String(s).matchAll(/(\d{1,2})(?:\s*[–-]\s*(\d{1,2}))?\s+(Oca|Şub|Mar|Nis|May|Haz|Tem|Ağu|Eyl|Eki|Kas|Ara)\b/g)){
    const mo = AY[m[3]], a = +m[1], b = m[2] ? +m[2] : a;
    if (aralik) for (let d = a; d <= b; d++) out.push(iso(d, mo)); else { out.push(iso(a, mo)); if (b !== a) out.push(iso(b, mo)); }
  }
  return out;
}
const yaziAl = (v, out = []) => { if (typeof v === "string") out.push(v); else if (v && typeof v === "object") for (const x of Object.values(v)) yaziAl(x, out); return out; };

const DOSYA = { tr: n => n === 1 ? "data.json" : `d${n}.json`, en: n => `i${n}.json` };
const sonuc = { bugun: BUGUN, uyusmazlik: [] };
for (const [prog, SD] of [["tr", SD_TR], ["en", SD_EN]]) for (const n of [1, 2, 3]){
  const f = join(VERI, DOSYA[prog](n));
  if (!existsSync(f)) continue;
  const D = JSON.parse(readFileSync(f, "utf8"));
  const sinavGunu = new Map();   // gün -> satır başlıkları
  const ekle = (d, t) => { if (!sinavGunu.has(d)) sinavGunu.set(d, []); sinavGunu.get(d).push(t); };
  for (const e of D.events || []){
    const U = String(e.t || "").toLocaleUpperCase("tr");
    const baskaDonem = (U.match(/D[ÖO]NEM\s*-?\s*(\d)\s*-?\s*S[İI]NAV/) || [])[1];
    if (baskaDonem && +baskaDonem !== n) continue;
    if (/SEÇMELİ DERS SINAV/.test(U)) continue;   // seçmeli ders sınavları Sınav·Not'ta bilerek gösterilmez (yalnız Program sekmesi)
    const sinav = prog === "en" ? (e.k === "exam" || e.us || (/SINAV/.test(U) && !/^SERBEST/.test(U)))
      : (/SINAV|SÖZLÜ SINAV/.test(U) && !/^SERBEST/.test(U));
    if (sinav) ekle(e.d, e.t);
  }
  for (const u of D.uyg || []) if (/sınav/i.test(u.n)) ekle(u.d, u.n);
  const anahtar = prog + n;
  const tablodaki = new Map(), kapsanan = new Set();   // gün -> nerede yazıyor; aralıkların içi dahil
  for (const [id, x] of Object.entries(SD[n] || {})) for (const s of yaziAl(x)){
    for (const d of tarihler(s)){ if (!tablodaki.has(d)) tablodaki.set(d, []); tablodaki.get(d).push(`${id}: ${s.slice(0, 90)}`); }
    for (const d of tarihler(s, true)) kapsanan.add(d);
  }
  for (const [d, yer] of tablodaki){
    if (sinavGunu.has(d) || ISTISNA[`${anahtar}:${d}`]) continue;
    sonuc.uyusmazlik.push({ program: prog === "tr" ? `Dönem ${n}` : `İngilizce Tıp Dönem ${n}`, tur: "tabloda var, programda o gün sınav yok", gun: d, yer: [...new Set(yer)].slice(0, 3) });
  }
  for (const [d, satir] of sinavGunu){
    if (d < BUGUN || kapsanan.has(d)) continue;
    sonuc.uyusmazlik.push({ program: prog === "tr" ? `Dönem ${n}` : `İngilizce Tıp Dönem ${n}`, tur: "programda sınav var, Sınav·Not tablosunda yok", gun: d, yer: [...new Set(satir)].slice(0, 3) });
  }
}
if (JSONOUT) writeFileSync(JSONOUT, JSON.stringify(sonuc, null, 1));
if (!sonuc.uyusmazlik.length){ console.log("Sınav·Not tablosu programla tutarlı."); process.exit(0); }
console.log(`UYUŞMAZLIK: Sınav·Not tablosunda ${sonuc.uyusmazlik.length} tarih programla uyuşmuyor:`);
for (const u of sonuc.uyusmazlik) console.log(`  ${u.program} · ${u.gun} · ${u.tur} · ${u.yer.join(" | ")}`);
process.exit(1);
