"""Bütün kaynak dosyalarını önceden indirir ve kaynak imzasını hesaplar (otomatik güncelleme için).

Kullanım:
  python3 tools/kaynaklar.py indir --out out/cache            # Dönem 2–5 ve amfi kaynakları (paralel)
  python3 tools/kaynaklar.py imza data out/cache               # indirilen dosyalardan tek bir imza (stdout)

- "indir", build_all.py'nin --cache ile okuduğu adlarla yazar (d3_ders_A.json, d3_ogruye_A.xlsx, amfi.json …).
  İndirilemeyen dosya yazılmaz; build_all.py o dosyayı kendisi yeniden indirmeyi dener ve hatayı orada bildirir.
  Derleme mantığı değişmez: aynı dosyalar, aynı okuyucu.
- "imza": klasörlerdeki her dosyanın adı ve içeriğinin SHA-256 özeti -> tek özet. Bir dosya değişirse, eksik
  kalırsa ya da yeni bir dosya gelirse imza değişir (yani şüphede "değişti" sayılır, tam güncelleme yapılır).
"""
import hashlib
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from multi import common  # noqa: E402
from multi.build_all import SOURCES, AMFI, drive_file  # noqa: E402


def indir(out):
    os.makedirs(out, exist_ok=True)
    isler = [(0, "amfi", AMFI)] + [(d, k, sp) for d in sorted(SOURCES) for k, sp in SOURCES[d].items()]

    def bir(j):
        d, k, (tur, fid) = j
        ad = f"d{d}_{k}" if d else k
        try:
            if tur == "sheet":
                v = common.gsheet_download(fid)
                gecici = os.path.join(out, ad + ".json.tmp")
                json.dump(v, open(gecici, "w", encoding="utf-8"), ensure_ascii=False)
                os.replace(gecici, os.path.join(out, ad + ".json"))
            else:
                ext = {"xlsx": ".xlsx", "docx": ".docx"}[tur]
                gecici = os.path.join(out, ad + ext + ".tmp")
                drive_file(fid, gecici)
                os.replace(gecici, os.path.join(out, ad + ext))
            return ad, None
        except Exception as e:  # noqa: BLE001
            return ad, str(e)[:160]

    with ThreadPoolExecutor(max_workers=8) as ex:
        sonuc = list(ex.map(bir, isler))
    for ad, hata in sonuc:
        print(f"  {'indirildi' if not hata else 'İNDİRİLEMEDİ'}: {ad}" + (f" ({hata})" if hata else ""))
    return sum(1 for _, h in sonuc if h)


def imza(klasorler):
    h = hashlib.sha256()
    for k in klasorler:
        if not os.path.isdir(k):
            h.update(f"[yok:{k}]".encode())
            continue
        for ad in sorted(os.listdir(k)):
            p = os.path.join(k, ad)
            if not os.path.isfile(p) or ad.endswith(".tmp") or ad.endswith(".log"):
                continue
            h.update(ad.encode() + b"\0" + hashlib.sha256(open(p, "rb").read()).digest())
    return h.hexdigest()[:32]


if __name__ == "__main__":
    if len(sys.argv) >= 2 and sys.argv[1] == "indir":
        out = sys.argv[sys.argv.index("--out") + 1] if "--out" in sys.argv else "out/cache"
        n = indir(out)
        print(f"indirilemeyen: {n}")
        sys.exit(0)
    if len(sys.argv) >= 3 and sys.argv[1] == "imza":
        print(imza(sys.argv[2:]))
        sys.exit(0)
    print(__doc__)
    sys.exit(2)
