"""Bütün kaynak dosyalarını önceden indirir ve kaynak imzasını hesaplar (otomatik güncelleme için).

Kullanım:
  python3 tools/kaynaklar.py indir --out out/cache            # Türkçe Dönem 2–6, İngilizce Dönem 1–6 ve amfi kaynakları (paralel)
  python3 tools/kaynaklar.py imza data out/cache               # indirilen dosyalardan tek bir imza (stdout)

- "indir", build_all.py'nin --cache ile okuduğu adlarla yazar (d3_ders_A.json, d3_ogruye_A.xlsx, i2_ders.json, amfi.json …).
  Birden çok dönemin kullandığı dosya (İngilizce Dönem 3'ün Türkçe A grubu dosyaları) bir kez indirilir, diğer adla kopyalanır.
  İndirilemeyen dosya yazılmaz; build_all.py o dosyayı kendisi yeniden indirmeyi dener ve hatayı orada bildirir.
  Derleme mantığı değişmez: aynı dosyalar, aynı okuyucu.
- "imza": klasörlerdeki her dosyanın adı ve içeriğinin SHA-256 özeti -> tek özet. Bir dosya değişirse, eksik
  kalırsa ya da yeni bir dosya gelirse imza değişir (yani şüphede "değişti" sayılır, tam güncelleme yapılır).
"""
import hashlib
import json
import os
import shutil
import sys
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from multi import common  # noqa: E402
from multi.build_all import TUM, AMFI, drive_file, onek, sira  # noqa: E402


def indir(out):
    os.makedirs(out, exist_ok=True)
    tum = [(0, "amfi", AMFI)] + [(d, k, sp) for d in sorted(TUM, key=sira) for k, sp in TUM[d].items()]
    isler, kopya, gorulen = [], [], {}
    for d, k, sp in tum:   # aynı dosya bir kez indirilir
        ad = f"{onek(d)}_{k}" if d else k
        if sp in gorulen:
            kopya.append((gorulen[sp], ad, sp[0]))
        else:
            gorulen[sp] = ad
            isler.append((d, k, sp))

    def bir(j):
        d, k, (tur, fid) = j
        ad = f"{onek(d)}_{k}" if d else k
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
    hatali = {ad for ad, h in sonuc if h}
    for kaynak, ad, tur in kopya:
        ext = ".json" if tur == "sheet" else {"xlsx": ".xlsx", "docx": ".docx"}[tur]
        if kaynak in hatali:
            sonuc.append((ad, "aynı dosya (" + kaynak + ") indirilemedi"))
            continue
        shutil.copyfile(os.path.join(out, kaynak + ext), os.path.join(out, ad + ext))
        sonuc.append((ad, None))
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
