#!/usr/bin/env python3
"""Program verilerini yayınlanacak sitede (_site) herkese açık olmaktan çıkarır.

- data.json, d2..d6.json (Türkçe Tıp) ve i1..i6.json (İngilizce Tıp), her yayında yeniden üretilen rastgele (tahmin edilemez) bir klasöre taşınır;
  o klasörün adı yalnız sunucu fonksiyonlarına (functions/_veri.js) yazılır, sayfaya hiç gitmez.
- Giriş dizini (ogr.json) tek parça yayınlanmaz: her öğrencinin kaydı o klasörde ayrı küçük bir dosyadır
  (k/<karma>.json). Böylece bütün öğrenci listesi kimseye toplu olarak gitmez.
- Sayfanın açılışı için gereken herkese açık bilgiler (karma ayarı, son kontrol saati, erişim mesajları)
  durum.json'a yazılır.
- Her dönem programının imzası ("sig": son kontrol saati dışındaki bütün içeriğin özeti) hem program dosyasına
  hem durum.json'a (donem: {n: {sig, lastCheck}}) yazılır. Açık duran sayfa önce durum.json'a bakar (sunucu
  fonksiyonu çalışmaz, günlük istek sınırına sayılmaz); programı yalnız imza değiştiyse yeniden indirir.
Kullanım: python3 tools/kasa.py _site sunucu/veri.js
"""
import hashlib
import json
import os
import secrets
import sys


def imza(d):
    """programın son kontrol saati dışındaki bütün içeriği (saatlik kontrolde yalnız lastCheck değişir)"""
    return hashlib.sha256(json.dumps({k: v for k, v in d.items() if k not in ("lastCheck", "sig")},
                                     sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]


def main():
    site, veri_js = sys.argv[1], sys.argv[2]
    tok = secrets.token_hex(16)
    kasa = os.path.join(site, "_d", tok)
    os.makedirs(os.path.join(kasa, "k"))
    d1 = json.load(open(os.path.join(site, "data.json"), encoding="utf-8"))
    ogr_p = os.path.join(site, "ogr.json")
    ogr = json.load(open(ogr_p, encoding="utf-8")) if os.path.exists(ogr_p) else {"sk": {}, "kdf": d1["kdf"]}

    # öğrenci kayıtları: karma → {dönem: kayıt}; Dönem 1 kayıtları data.json'da da var (eski dizin), ikisi birleşir
    sk = {h: dict(r) for h, r in (ogr.get("sk") or {}).items()}
    for h, rec in (d1.get("sk") or {}).items():
        sk.setdefault(h, {}).setdefault("1", rec)
    for h, recs in sk.items():
        json.dump(recs, open(os.path.join(kasa, "k", h + ".json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))

    durum = {k: d1.get(k) for k in ("kdf", "lastCheck", "built", "hash", "amfiWeek", "schedule") if k in d1}
    durum["kdf"] = ogr.get("kdf") or d1["kdf"]
    durum["erisim"] = ogr.get("erisim") or {}

    d1.pop("sk", None)   # öğrenci dizini program dosyasında da durmaz
    d1["sig"] = imza(d1)
    durum["donem"] = {"1": {"sig": d1["sig"], "lastCheck": d1.get("lastCheck")}}
    json.dump(d1, open(os.path.join(kasa, "data.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    os.remove(os.path.join(site, "data.json"))
    # Türkçe Tıp d2..d6.json (anahtar "2".."6"), İngilizce Tıp i1..i6.json (anahtar "i1".."i6")
    for anahtar, ad in [(str(n), f"d{n}.json") for n in (2, 3, 4, 5, 6)] + [(f"i{n}", f"i{n}.json") for n in range(1, 7)]:
        p = os.path.join(site, ad)
        if os.path.exists(p):
            d = json.load(open(p, encoding="utf-8"))
            d["sig"] = imza(d)
            durum["donem"][anahtar] = {"sig": d["sig"], "lastCheck": d.get("lastCheck")}
            json.dump(d, open(os.path.join(kasa, ad), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
            os.remove(p)
    json.dump(durum, open(os.path.join(site, "durum.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    if os.path.exists(ogr_p):
        os.remove(ogr_p)

    # eski herkese açık adreslere içi boş dosya: Cloudflare önbelleğindeki eski kopyaların yerini alır
    for f in ("data.json", "ogr.json", "d2.json", "d3.json", "d4.json", "d5.json", "d6.json"):
        open(os.path.join(site, f), "w").write('{"tasindi":true}')

    # olmayan bir dosya istenince Cloudflare ana sayfayı döndürmesin, gerçekten "bulunamadı" desin
    open(os.path.join(site, "404.html"), "w", encoding="utf-8").write(
        '<!DOCTYPE html><html lang="tr"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
        '<title>Bulunamadı · Hemsefer</title><meta name="robots" content="noindex">'
        '<body style="font:16px system-ui;text-align:center;padding:48px 16px"><p>Bu sayfa bulunamadı.</p><p><a href="/">Hemsefer</a></p></body></html>')

    os.makedirs(os.path.dirname(veri_js) or ".", exist_ok=True)
    open(veri_js, "w").write(f'// yayın sırasında üretilir; depoya eklenmez\nexport const VERI = "/_d/{tok}";\n')
    print(f"Veri kasası hazır: {len(sk)} öğrenci kaydı, dönem dosyaları gizli klasörde.")


if __name__ == "__main__":
    main()
