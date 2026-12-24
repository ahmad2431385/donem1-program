// Kod kapısı: index.html, tanitim/index.html ve sayac/index.html'deki satır içi betikler ve sitenin .js dosyaları sözdizimi açısından derlenebiliyor mu?
// (Küçültücü bozuk bir betiği hata vermeden olduğu gibi bırakabildiği için yayından önce ayrıca denetlenir.)
// Betikler çalıştırılmaz, yalnız derlenir. Kullanım: node test/js_sozdizimi.mjs [klasör]
import { readFileSync, existsSync, readdirSync } from "node:fs";
import { join } from "node:path";
import vm from "node:vm";

const KOK = process.argv[2] || ".";
let hata = 0, sayi = 0;
const dene = (ad, kod) => {
  sayi++;
  try { new vm.Script(kod, { filename: ad }); }
  catch (e) { hata++; console.log(`HATA ${ad}: ${e.message}`); }
};
for (const sayfa of ["index.html", "tanitim/index.html", "sayac/index.html"]) {
if (!existsSync(join(KOK, sayfa))) continue;
const html = readFileSync(join(KOK, sayfa), "utf8");
let i = 0;
for (const m of html.matchAll(/<script(\s[^>]*)?>([\s\S]*?)<\/script>/gi)) {
  const attr = m[1] || "";
  i++;
  if (/\bsrc=/.test(attr) || /type=["']?(application\/(ld\+)?json|text\/template|module)/i.test(attr)) continue;
  dene(`${sayfa} betik ${i}`, m[2]);
}
}
for (const f of readdirSync(KOK).filter(f => f.endsWith(".js"))) dene(f, readFileSync(join(KOK, f), "utf8"));
if (existsSync(join(KOK, "ornek/ornek.js"))) dene("ornek/ornek.js", readFileSync(join(KOK, "ornek/ornek.js"), "utf8"));
if (existsSync(join(KOK, "sayac"))) for (const f of readdirSync(join(KOK, "sayac")).filter(f => f.endsWith(".js"))) dene(`sayac/${f}`, readFileSync(join(KOK, "sayac", f), "utf8"));
console.log(hata ? `${hata}/${sayi} betik derlenemedi` : `${sayi} betik derlendi, sözdizimi hatası yok`);
process.exit(hata ? 1 : 0);
