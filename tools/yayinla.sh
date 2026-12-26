#!/usr/bin/env bash
# Siteyi hazırlar (küçültür, betikleri karıştırır) ve Cloudflare Pages'e yükler: https://hemsefer.com
# Gerekenler: CF_PROJE, CLOUDFLARE_ACCOUNT_ID, CLOUDFLARE_API_TOKEN ortam değişkenleri.
# Küçültme ya da karıştırma başarısız olursa sayfa bir önceki hâliyle (okunur ama çalışır) yayınlanır.
set -uo pipefail
rm -rf _site && mkdir _site
cp index.html yemek.json yemek.css yemek.js ezan.json ezan.css ezan.js rehber.css rehber.js canli.js data.json desc.json manifest.json icon-180.png icon-512.png icon-maskable-512.png icon.svg .nojekyll _site/
for f in ogr.json d2.json d3.json d4.json d5.json d6.json i1.json i2.json i3.json i4.json i5.json i6.json kampus.json; do [ -f "$f" ] && cp "$f" _site/; done
[ -d img ] && cp -r img _site/
# Pages yönlendirme/başlık kuralları (yoksa atlanır)
for f in _redirects _headers; do [ -f "$f" ] && cp "$f" _site/; done
[ -d sayac ] && cp -r sayac _site/
[ -d tanitim ] && cp -r tanitim _site/   # giriş yapmamış ziyaretçinin gördüğü tanıtım ve giriş sayfası
[ -d ornek ] && cp -r ornek _site/       # tanıtım sayfasındaki örnek programın sabit verisi
[ -d yonetim ] && cp -r yonetim _site/   # bildirimleri okuma ekranı (şifreli; veriler /api/yonetim)
[ -d harita-duzenle ] && cp -r harita-duzenle _site/   # harita düzenleyici (bağlantısı yok; yalnız bina izleri, öğrenci verisi yok)

# erişim ayarları (erisim.json): site kapalıysa yalnız kapalı sayfası, kapalı dönemlerin verisi yüklenmez,
# engelli numaralar giriş listesinden çıkar. Ayar dosyası bozuksa yayın yapılmaz (sitede önceki hâli kalır).
python3 tools/erisim.py erisim.json _site || { echo "HATA: erisim.json uygulanamadı; yayın yapılmadı."; exit 1; }

# veriler herkese açık olmaktan çıkar: dönem dosyaları gizli klasöre, öğrenci dizini kişi başına dosyalara;
# yalnız sunucu fonksiyonları (functions/, sunucu/) yerlerini bilir
[ -f _site/index.html ] && grep -q "Hemsefer · kapalı" _site/index.html || python3 tools/kasa.py _site sunucu/veri.js || { echo "HATA: veri kasası hazırlanamadı; yayın yapılmadı."; exit 1; }
[ -f sunucu/veri.js ] || printf 'export const VERI = "/_d/yok";\n' > sunucu/veri.js

# adres kilidi: yayınlanan kopya yalnız hemsefer.com'da çalışır (eski hemsefer.com: sayfa bulunamadı)
for p in _site/index.html _site/sayac/index.html _site/tanitim/index.html; do [ -f "$p" ] && sed -i 's/^const KILIT = false;/const KILIT = true;/' "$p"; done

MIN='{"compress":{"passes":2},"mangle":{"toplevel":true},"format":{"comments":false}}'
# araçlar: iş akışı önbellekten hazır verdiyse (ARACLAR klasörü) oradan, yoksa her seferinde indirilir (aynı sürümler)
A="${ARACLAR:-}"
if [ -n "$A" ] && [ -x "$A/node_modules/.bin/html-minifier-terser" ]; then KUCULT="$A/node_modules/.bin/html-minifier-terser"; else KUCULT="npx --yes html-minifier-terser@7.2.0"; fi
if [ -n "$A" ] && [ -x "$A/node_modules/.bin/wrangler" ]; then WR="$A/node_modules/.bin/wrangler"; else WR="npx --yes wrangler@3"; fi
for p in index.html sayac/index.html tanitim/index.html; do
  [ -f "$p" ] && [ -f "_site/$p" ] || continue
  grep -q "Hemsefer · kapalı" "_site/$p" && continue
  $KUCULT --collapse-whitespace --conservative-collapse --remove-comments --minify-css true \
    --minify-js "$MIN" -o "_site/$p.min" "_site/$p" && mv "_site/$p.min" "_site/$p" || echo "uyarı: $p küçültülemedi; olduğu gibi yayınlanıyor."
done
if { [ -n "$A" ] && [ -d "$A/node_modules/javascript-obfuscator" ] && export NODE_PATH="$A/node_modules"; } || npm i --no-save --no-audit --no-fund --silent javascript-obfuscator@4.1.1; then
  for p in index.html sayac/index.html tanitim/index.html; do
    [ -f "_site/$p" ] || continue
    node tools/obfuscate.js "_site/$p" "_site/$p.obf" && mv "_site/$p.obf" "_site/$p" || echo "uyarı: $p karıştırılamadı; küçültülmüş hâli yayınlanıyor."
  done
else echo "uyarı: karıştırıcı kurulamadı; küçültülmüş sayfa yayınlanıyor."; fi

# geçici bir hata olursa 30 sn sonra bir kez daha denenir
for i in 1 2; do
  $WR pages deploy _site --project-name="$CF_PROJE" --branch=main --commit-dirty=true && exit 0
  [ "$i" = 1 ] && { echo "Yükleme başarısız, 30 sn sonra yeniden deneniyor"; sleep 30; }
done
echo "HATA: site Cloudflare'e yüklenemedi; sitede önceki hâli duruyor."; exit 1
