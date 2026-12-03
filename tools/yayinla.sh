#!/usr/bin/env bash
# Siteyi hazırlar (küçültür, betikleri karıştırır) ve Cloudflare Pages'e yükler: https://hemdem.pages.dev
# Gerekenler: CF_PROJE, CLOUDFLARE_ACCOUNT_ID, CLOUDFLARE_API_TOKEN ortam değişkenleri.
# Küçültme ya da karıştırma başarısız olursa sayfa bir önceki hâliyle (okunur ama çalışır) yayınlanır.
set -uo pipefail
rm -rf _site && mkdir _site
cp index.html data.json desc.json manifest.json icon-180.png icon-512.png icon-maskable-512.png icon.svg .nojekyll _site/
for f in ogr.json d2.json d3.json d4.json d5.json kampus.json; do [ -f "$f" ] && cp "$f" _site/; done
[ -d img ] && cp -r img _site/
[ -d sayac ] && cp -r sayac _site/

# erişim ayarları (erisim.json): site kapalıysa yalnız kapalı sayfası, kapalı dönemlerin verisi yüklenmez,
# engelli numaralar giriş listesinden çıkar. Ayar dosyası bozuksa yayın yapılmaz (sitede önceki hâli kalır).
python3 tools/erisim.py erisim.json _site || { echo "HATA: erisim.json uygulanamadı; yayın yapılmadı."; exit 1; }

MIN='{"compress":{"passes":2},"mangle":{"toplevel":true},"format":{"comments":false}}'
for p in index.html sayac/index.html; do
  [ -f "$p" ] && [ -f "_site/$p" ] || continue
  grep -q "Hemdem · kapalı" "_site/$p" && continue
  npx --yes html-minifier-terser@7.2.0 --collapse-whitespace --conservative-collapse --remove-comments --minify-css true \
    --minify-js "$MIN" -o "_site/$p.min" "$p" && mv "_site/$p.min" "_site/$p" || echo "uyarı: $p küçültülemedi; olduğu gibi yayınlanıyor."
done
if npm i --no-save --no-audit --no-fund --silent javascript-obfuscator@4.1.1; then
  for p in index.html sayac/index.html; do
    [ -f "_site/$p" ] || continue
    node tools/obfuscate.js "_site/$p" "_site/$p.obf" && mv "_site/$p.obf" "_site/$p" || echo "uyarı: $p karıştırılamadı; küçültülmüş hâli yayınlanıyor."
  done
else echo "uyarı: karıştırıcı kurulamadı; küçültülmüş sayfa yayınlanıyor."; fi

# geçici bir hata olursa 30 sn sonra bir kez daha denenir
for i in 1 2; do
  npx --yes wrangler@3 pages deploy _site --project-name="$CF_PROJE" --branch=main --commit-dirty=true && exit 0
  [ "$i" = 1 ] && { echo "Yükleme başarısız, 30 sn sonra yeniden deneniyor"; sleep 30; }
done
echo "HATA: site Cloudflare'e yüklenemedi; sitede önceki hâli duruyor."; exit 1
