"""Yayın sonrası canlı doğrulama: Cloudflare'e yüklenen site gerçekten yeni veriyi sunuyor mu?

Yükleme "başarılı" bitse de canlı sitenin eski hâlde kalması (önbellek, yarım yükleme, yanlış proje) fark edilmesin
diye yayından hemen sonra:
  1) https://hemsefer.com/ ve giriş yapmamış ziyaretçinin yönlendirildiği /tanitim/ açılıyor mu, beklenen sayfa mı,
  2) durum.json'daki özet (hash) ve son kontrol saati yeni derlenen _site/durum.json ile aynı mı,
  3) her dönem için bir öğrencinin karmasıyla /api/donem/<n> isteği yapılır, gelen verinin özeti depodaki dosyayla
     aynı mı (numara kullanılmaz; karmalar ogr.json'dan).
Yayılma birkaç saniye sürebildiği için 2 dakikaya kadar yeniden denenir. Sorun sürerse ve --onar verildiyse site bir
kez daha yayınlanır (yeni yayın, yeni kasa klasörü) ve yeniden doğrulanır: 10 Aralık 2026 21:02'deki yayın Cloudflare'de
"başarılı" bitmesine rağmen bir saat boyunca kasayı okuyamadı (bütün girişler 404); bir sonraki yayın düzeltti.
Sonuç --out dosyasına yazılır; sorun "Bildirim" adımıyla e-postayla bildirilir. Çıkış kodu her zaman 0.

Kullanım: python3 tools/canli_dogrula.py --site _site --out out/canli_dogrula.json [--onar tools/yayinla.sh]
"""
import argparse
import json
import os
import subprocess
import time
import urllib.request

SITE = "https://hemsefer.com"
UA = {"User-Agent": "hemsefer-canli-dogrulama/1.0", "Cache-Control": "no-cache"}
DOSYA = {**{str(n): f"d{n}.json" for n in range(2, 7)}, "1": "data.json", **{f"i{n}": f"i{n}.json" for n in range(1, 7)}}


def get(yol):
    sep = "&" if "?" in yol else "?"
    with urllib.request.urlopen(urllib.request.Request(f"{SITE}{yol}{sep}t={int(time.time())}", headers=UA), timeout=30) as r:
        return r.status, r.read()


def kontrol(site, kok):
    sorun = []
    try:
        st, b = get("/")
        if st != 200 or b"Hemsefer" not in b:
            sorun.append(f"ana sayfa beklenen sayfa değil (HTTP {st})")
    except Exception as e:  # noqa: BLE001
        sorun.append(f"ana sayfa açılmadı ({str(e)[:80]})")
    if os.path.exists(os.path.join(site, "tanitim", "index.html")):
        try:
            st, b = get("/tanitim/")
            if st != 200 or b'id="gir"' not in b.replace(b"id=gir", b'id="gir"'):
                sorun.append(f"tanıtım ve giriş sayfası beklenen sayfa değil (HTTP {st})")
        except Exception as e:  # noqa: BLE001
            sorun.append(f"tanıtım ve giriş sayfası açılmadı ({str(e)[:80]})")
    yerel = json.load(open(os.path.join(site, "durum.json"), encoding="utf-8"))
    try:
        canli = json.loads(get("/durum.json")[1])
        for k in ("hash", "lastCheck"):
            if canli.get(k) != yerel.get(k):
                sorun.append(f"durum.json {k}: canlıda {canli.get(k)}, yüklenen {yerel.get(k)}")
    except Exception as e:  # noqa: BLE001
        sorun.append(f"durum.json okunamadı ({str(e)[:80]})")
    sk = json.load(open(os.path.join(kok, "ogr.json"), encoding="utf-8")).get("sk", {})
    acik = set(((yerel.get("erisim") or {}).get("kapaliDonemler") or {}).keys()) if isinstance((yerel.get("erisim") or {}).get("kapaliDonemler"), dict) else set()
    for n, f in DOSYA.items():
        if not os.path.exists(os.path.join(kok, f)) or n in acik:
            continue
        h = next((h for h, r in sk.items() if n in r), None)
        if not h:
            continue
        beklenen = json.load(open(os.path.join(kok, f), encoding="utf-8")).get("hash")
        try:
            gelen = json.loads(get(f"/api/donem/{n}?h={h}")[1]).get("hash")
            if gelen != beklenen:
                sorun.append(f"Dönem {n}: canlıdaki veri özeti {gelen}, depodaki {beklenen}")
        except Exception as e:  # noqa: BLE001
            sorun.append(f"Dönem {n}: canlı veri alınamadı ({str(e)[:80]})")
    return sorun


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--site", default="_site")
    ap.add_argument("--kok", default=".")
    ap.add_argument("--out", required=True)
    ap.add_argument("--onar", help="sorun sürerse bir kez çalıştırılacak yeniden yayın komutu")
    a = ap.parse_args()
    def dene():
        s = []
        for i in range(6):   # yayılma için en çok ~2 dakika
            s = kontrol(a.site, a.kok)
            if not s:
                return s, i + 1
            time.sleep(20)
        return s, 6
    sorun, deneme = dene()
    onarim = None
    if sorun and a.onar:
        print("Canlı doğrulama: SORUN (" + " | ".join(sorun) + "); site yeniden yayınlanıyor.", flush=True)
        kod = subprocess.call(a.onar, shell=True)
        if kod == 0:
            sorun, deneme = dene()
            onarim = "yeniden yayınlandı, " + ("düzeldi" if not sorun else "düzelmedi")
        else:
            onarim = f"yeniden yayın başarısız (çıkış {kod})"
            sorun = sorun + ["Sorunu gidermek için yapılan yeniden yayın başarısız oldu."]
    json.dump({"sorun": sorun, "deneme": deneme, "onarim": onarim}, open(a.out, "w", encoding="utf-8"), ensure_ascii=False)
    print("Canlı doğrulama: " + ("site yeni veriyi sunuyor." if not sorun else "SORUN: " + " | ".join(sorun))
          + (f" ({onarim})" if onarim else ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
