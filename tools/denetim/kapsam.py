"""Kaynak kapsamı: fakültenin kaynak dosyalarında yazan her metin, derlenmiş program dosyasında bir yerde geçiyor mu?

Derleyiciden bağımsız bir kontroldür: kaynaktaki her dolu hücrenin metni (tarih, saat, sayı ve çok kısa hücreler hariç)
o dönemin çıktısındaki metinlerde (ders adı, hoca, dilim, yer, amfi satırı …) aranır. Hiç geçmeyen hücreler listelenir.
Listede kalan her hücre ya bilinçli olarak alınmayan bir bilgidir (başlık, açıklama, imza …) ya da derleyicinin sessizce
düşürdüğü bir ders/uygulamadır. İlk çalıştırmada liste elle gözden geçirilir; bilinçli olanlar izin listesine yazılır.

Kullanım: python3 tools/denetim/kapsam.py --cache out/cache --d1 data --cikti . [--rapor out/kapsam.json] [--yalniz 2,i3]
"""
import argparse
import json
import os
import re
import sys
from collections import defaultdict

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from multi import common  # noqa: E402
from multi.build_all import TUM, onek  # noqa: E402

TARIH = re.compile(r"^\W*(\d{1,2}[./]\d{1,2}[./]\d{2,4}|\d{4}-\d{2}-\d{2}(\s+\d{2}:\d{2}:\d{2})?|\d{1,2}\s+\w+\s+\d{4}(\s+\w+)?)\W*$")
SAAT = re.compile(r"^[\d\s:.\-–/]+$")


def norm(s):
    s = common.up(common.clean(s))
    s = re.sub(r"[^0-9A-ZÇĞİÖŞÜ]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def metinler(v, out):
    if isinstance(v, str):
        n = norm(v)
        if n:
            out.add(n)
    elif isinstance(v, dict):
        for x in v.values():
            metinler(x, out)
    elif isinstance(v, list):
        for x in v:
            metinler(x, out)


def izgaralar(cache, donem, key, spec):
    kind, _ = spec
    ad = f"{onek(donem)}_{key}"
    if kind == "sheet":
        p = os.path.join(cache, ad + ".json")
        return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else None
    p = os.path.join(cache, ad + (".xlsx" if kind == "xlsx" else ".docx"))
    if not os.path.exists(p):
        return None
    if kind == "xlsx":
        return common.xlsx_grids(p)
    return {f"tablo{i+1}": t for i, t in enumerate(common.docx_tables(p))}


def ilgisiz(n):
    """öğrencinin programına girmesi beklenmeyen hücre: tarih, saat, sayı, tek sözcüklü kısa başlık"""
    return len(n) < 5 or SAAT.match(n) or TARIH.match(n) or re.fullmatch(r"[\d ]+", n)


def denetle(cikti_json, kaynaklar):
    corpus = set()
    metinler(cikti_json, corpus)
    blob = "\n".join(sorted(corpus))
    eksik, sayi = defaultdict(list), defaultdict(int)
    for ad, grids in kaynaklar:
        for sayfa, rows in (grids or {}).items():
            for ri, r in enumerate(rows):
                for ci, c in enumerate(r):
                    n = norm(c)
                    if not n or ilgisiz(n):
                        continue
                    sayi[ad] += 1
                    if n in corpus or n in blob:
                        continue
                    # uzun hücre: parçaları (satır, " - " ile ayrılmış bölümler) ayrı ayrı geçiyorsa yeterli
                    parca = [norm(p) for p in re.split(r"\n| - |/|\(|\)", str(c)) if len(norm(p)) >= 5]
                    if parca and all(p in blob for p in parca):
                        continue
                    eksik[ad].append({"sayfa": sayfa, "satir": ri + 1, "sutun": ci + 1, "metin": str(c)[:160]})
    return eksik, sayi


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", required=True)
    ap.add_argument("--cikti", default=".")
    ap.add_argument("--rapor", default=None)
    ap.add_argument("--yalniz", default="")
    a = ap.parse_args()
    yalniz = set(a.yalniz.split(",")) if a.yalniz else None
    rapor = {}
    for donem in TUM:
        if yalniz and str(donem) not in yalniz:
            continue
        f = os.path.join(a.cikti, f"{onek(donem)}.json")
        if not os.path.exists(f):
            continue
        cikti = json.load(open(f, encoding="utf-8"))
        cikti = {k: v for k, v in cikti.items() if k not in ("changes", "sk", "kdf")}
        kaynak = [(f"{onek(donem)}_{k}", izgaralar(a.cache, donem, k, sp)) for k, sp in TUM[donem].items() if k != "ogrenci"]
        eksik, sayi = denetle(cikti, kaynak)
        rapor[onek(donem)] = {k: {"hucre": sayi[k], "bulunamayan": len(eksik[k]), "ornek": eksik[k][:400]} for k in sayi}
        print(f"== {onek(donem)}")
        for k in sayi:
            print(f"   {k}: {sayi[k]} hücre, çıktıda bulunamayan {len(eksik[k])}")
            for e in eksik[k][:8]:
                print(f"      {e['sayfa']}!{e['satir']}:{e['sutun']}  {e['metin'][:110]!r}")
    if a.rapor:
        json.dump(rapor, open(a.rapor, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
