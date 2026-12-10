#!/usr/bin/env bash
# Fakültenin Drive'daki (herkese açık) kaynak dosyalarını indirir.
# Kullanım: tools/fetch.sh <klasör>
# Zorunlu dosyaların hepsi denenir; indirilemeyen her biri "HATA: indirilemedi: <dosya>" diye yazılır
# (otomatik güncelleme bildirimi hangi dosya olduğunu buradan okur) ve betik sonunda 1 ile çıkar.
set -euo pipefail
D="${1:-data}"; mkdir -p "$D"
HATA=0

get() { # $1 = url, $2 = hedef dosya
  curl -fsSL --retry 3 --retry-delay 5 -A "Mozilla/5.0" -o "$2" "$1"
}
is_xlsx() { [ "$(head -c 2 "$1" 2>/dev/null)" = "PK" ]; }

drive() { # zorunlu xlsx dosyası: $1 = fileId, $2 = hedef
  if get "https://drive.google.com/uc?export=download&id=$1" "$2" && is_xlsx "$2"; then echo "indirildi: $2"
  else rm -f "$2"; echo "HATA: indirilemedi: $2"; HATA=1; fi
}

drive 1FcXgJIn7L9oFJKFCGLrSeefXHocrToAe "$D/ders.xlsx"
drive 1fdYXS38zxnWCoWYsFDca3bPHa0PXzKJV "$D/uyg.xlsx"
drive 1oT06DD-PRquePt2iPr-DhSwjMWX5hb_l "$D/ogrenci.xlsx"

# Haftalık amfi programı: bütün sayfaları (ana amfiler, Dahili Bilimler derslikleri, Simülasyon Merkezi …).
# Bir sayfası eksik okunursa o salonlar "kaldırıldı" görünürdü; bu yüzden indirilemezse güncelleme yapılmaz.
rm -f "$D/amfi.json"
python3 - "$D/amfi.json" <<'PY' || { echo "HATA: indirilemedi: $D/amfi.json"; HATA=1; }
import json, os, sys
sys.path.insert(0, "tools")
from multi.common import gsheet_download
sheets = gsheet_download("1uCfBw8_mRI47Am2SrijTiOYP71jl1ZWatu26sXrJLJw")
if not sheets or not any(len(g) > 20 for g in sheets.values()):
    sys.exit("amfi programı boş geldi")
json.dump(sheets, open(sys.argv[1], "w", encoding="utf-8"), ensure_ascii=False)
print(f"indirildi: {sys.argv[1]} ({len(sheets)} sayfa: {', '.join(sheets)})")
PY

# İsteğe bağlı: Yaşamın Moleküler Temelleri PDÖ grupları. İndirilemezse önceki gruplar korunur.
if get "https://drive.google.com/uc?export=download&id=1i7xq3uRfMV_bgHqYH7MH3KKuIxLug3ki" "$D/pdo.xlsx" && is_xlsx "$D/pdo.xlsx"; then
  echo "indirildi: $D/pdo.xlsx"
else
  rm -f "$D/pdo.xlsx"; echo "uyarı: pdo.xlsx indirilemedi, önceki PDÖ grupları korunacak"
fi

# İsteğe bağlı: seçmeli ders amfi programı. İndirilemezse önceki liste korunur.
if get "https://drive.google.com/uc?export=download&id=1QeZqtxNLkRj1pViCGyP6_rWbFp61PulE" "$D/secmeli.xlsx" && is_xlsx "$D/secmeli.xlsx"; then
  echo "indirildi: $D/secmeli.xlsx"
else
  rm -f "$D/secmeli.xlsx"; echo "uyarı: secmeli.xlsx indirilemedi, önceki liste korunacak"
fi

exit $HATA
