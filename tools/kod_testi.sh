#!/usr/bin/env bash
# Kod kapısı: yayından önce birim testleri ve betiklerin sözdizimi (tarayıcı gerekmez, birkaç saniye).
# Başarısız olursa site yayınlanmaz (pages.yml) ya da bu güncellemede yayın atlanır ve e-postayla bildirilir (guncelle.yml).
# Gerekenler: python3 + openpyxl + pytest, node.
set -uo pipefail
cd "$(dirname "$0")/.."
kod=0
python3 -m pytest test/ -q -p no:cacheprovider || kod=1
node test/js_sozdizimi.mjs . || kod=1
[ "$kod" = 0 ] && echo "Kod testi: geçti." || echo "KOD TESTİ BAŞARISIZ: site bu kodla yayınlanmamalı."
exit $kod
