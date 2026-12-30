#!/usr/bin/env python3
"""Bağımsız uçtan uca denetim: haftalık amfi programı -> arayüzde gösterilen salon.

Amfi programının (amfi.json, bütün sayfalar) her dolu hücresi için: hücre bir döneme ait görünüyorsa ("DÖNEM 3-TÜRKÇE-B …",
"DÖNEM 2 İNGİLİZCE …"), o dönemin en az bir öğrencisinin o gün o saatteki satırında bu salon görünüyor mu?
Ters yön: amfi haftasındaki ders satırlarından salonu boş kalanlar; aynı saatte o döneme ait amfi hücresi var mıydı?

Kullanım: python3 tools/denetim/amfi_kapsam.py --amfi <amfi.json> --dokum <arayuz_dokum çıktısı> [--json]
"""
import argparse, datetime as dt, json, re, sys, unicodedata

AYLAR = {"OCAK": 1, "ŞUBAT": 2, "MART": 3, "NİSAN": 4, "MAYIS": 5, "HAZİRAN": 6, "TEMMUZ": 7, "AĞUSTOS": 8,
         "EYLÜL": 9, "EKİM": 10, "KASIM": 11, "ARALIK": 12}


def U(s):
    return unicodedata.normalize("NFC", str(s or "")).replace("i", "İ").replace("ı", "I").upper()


def norm(s):
    return re.sub(r"[^0-9A-ZÇĞİÖŞÜ]", "", U(s))


def gun(s):
    m = re.match(r"\s*(\d{1,2})\s+([A-ZÇĞİÖŞÜ]+)\s+(\d{4})", U(s))
    if m and m.group(2) in AYLAR:
        try:
            return dt.date(int(m.group(3)), AYLAR[m.group(2)], int(m.group(1))).isoformat()
        except ValueError:
            return None
    return None


def saat(s):
    m = re.match(r"\s*(\d{1,2})[.:](\d{2})\s*-\s*(\d{1,2})[.:](\d{2})", str(s or ""))
    return (f"{int(m.group(1)):02d}:{m.group(2)}", f"{int(m.group(3)):02d}:{m.group(4)}") if m else None


def donem(t):
    T = U(t)
    m = re.search(r"D[ÖO]NEM\s*-?\s*(\d)", T)
    if not m:
        return None
    n = m.group(1)
    ing = bool(re.search(r"İNGİLİZCE|İNG\b|ENGLISH|(?<![A-ZÇĞİÖŞÜ])İ\s*-?\s*\d(?!\d|[.:]\d)", T)) or \
        (n in ("4", "5") and bool(re.search(r"(?<![A-ZÇĞİÖŞÜ])A\s*-?\s*\d?\s*GRUBU", T)))   # Dönem 4–5'te A grubu İngilizce Tıp
    return ("i" + n) if ing else n


def M(x):
    return int(x[:2]) * 60 + int(x[3:])


def hucreler(amfi, bas, son):
    for sayfa, rows in amfi.items():
        d, salon = None, None
        for r in rows:
            if not r:
                continue
            g = gun(r[0])
            if g:
                d, salon = g, None
                continue
            if U(r[0]).strip() == "SAAT":
                salon = [str(x or "").strip() for x in r]
                continue
            a = saat(r[0])
            if not (a and d and salon) or not (bas <= d <= son):
                continue
            for j in range(1, len(r)):
                t = str(r[j] or "").strip()
                if t and j < len(salon) and salon[j]:
                    yield sayfa, d, a, salon[j], t


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--amfi", required=True)
    ap.add_argument("--dokum", required=True)
    ap.add_argument("--bas", default=None, help="amfi haftasının ilk günü (varsayılan: amfi sayfasındaki ilk gün)")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--ornek", type=int, default=12)
    a = ap.parse_args()
    amfi = json.load(open(a.amfi, encoding="utf-8"))
    ilk = a.bas or next(gun(r[0]) for r in next(iter(amfi.values())) if r and gun(r[0]))
    son = (dt.date.fromisoformat(ilk) + dt.timedelta(days=6)).isoformat()
    dokum = json.load(open(a.dokum, encoding="utf-8"))["kayitlar"]
    by = {}
    for r in dokum:
        by.setdefault(r["k"], []).append(r)
    yansimadi, yansidi, donemsiz = [], 0, 0
    gorulen = set()
    metin = {}   # (gün, salon, metin) -> [saat dilimleri, kaçı yansıdı]
    hs = list(hucreler(amfi, ilk, son))
    for sayfa, d, (s, e), salon, t in hs:
        k = donem(t)
        if not k or k not in by:
            donemsiz += 1
            continue
        key = (d, s, salon, t)
        if key in gorulen:
            continue
        gorulen.add(key)
        ns = norm(salon)[:12]
        ok = False
        for r in by[k]:
            for x in r["gun"].get(d, []):
                if x.get("s") and M(x["s"]) < M(e) and M(s) < M(x.get("e") or x["s"]) + 1 and ns and ns in norm(x.get("where")):
                    ok = True
                    break
            if ok:
                break
        m = metin.setdefault((k, d, salon, t), {"sayfa": sayfa, "donem": k, "d": d, "salon": salon[:40], "t": t[:90], "dilim": [], "yansiyan": 0})
        m["dilim"].append(s)
        m["yansiyan"] += ok
        yansidi += ok
    yansimadi = [m for m in metin.values() if not m["yansiyan"]]
    # ters yön: amfi haftasındaki dersler (kind amfi), salonu boş
    salonsuz = {}
    for k, recs in by.items():
        for r in recs:
            for d, items in r["gun"].items():
                if not (ilk <= d <= son):
                    continue
                for x in items:
                    if x.get("kind") == "amfi" and not (x.get("where") or "").strip() and x.get("s"):
                        kk = (k, d, x["s"], (x.get("title") or "")[:50])
                        salonsuz.setdefault(kk, 0)
                        salonsuz[kk] += 1
    ayni_saatte = []
    for (k, d, s, t), n in sorted(salonsuz.items()):
        aday = [(sal, tt[:60]) for sy, dd, (ss, ee), sal, tt in hs if dd == d and donem(tt) == k and M(ss) <= M(s) < M(ee)]
        ayni_saatte.append({"donem": k, "d": d, "s": s, "t": t, "ogr_kaydi": n, "ayni_saatte_amfi": aday[:4]})
    rapor = {"hafta": [ilk, son], "hucre": len(hs), "doneme_ait": len(gorulen), "yansidi": yansidi, "yansimadi": yansimadi,
             "donemsiz_hucre": donemsiz, "yazi": len(metin), "salonsuz_ders": ayni_saatte}
    if a.json:
        print(json.dumps(rapor, ensure_ascii=False, indent=1))
        return
    print(f"Amfi haftası {ilk}–{son}: {len(hs)} hücre, döneme ait {len(gorulen)} (farklı yazı {len(metin)}); "
          f"hiçbir saat diliminde hiçbir öğrenciye yansımayan yazı {len(yansimadi)}; dönem yazmayan hücre {donemsiz}")
    for x in yansimadi[:a.ornek]:
        print("   [yansımadı]", json.dumps(x, ensure_ascii=False))
    eslesebilir = [x for x in ayni_saatte if x["ayni_saatte_amfi"]]
    print(f"Salonu boş ders satırı: {len(ayni_saatte)} (aynı saatte o döneme ait amfi hücresi olan: {len(eslesebilir)})")
    for x in eslesebilir[:a.ornek]:
        print("   [salonsuz, amfide aday var]", json.dumps(x, ensure_ascii=False))
    sys.exit(1 if yansimadi or eslesebilir else 0)


if __name__ == "__main__":
    main()
