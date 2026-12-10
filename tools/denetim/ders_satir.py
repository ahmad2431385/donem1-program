#!/usr/bin/env python3
"""Bağımsız denetim: doğrusal ders programları (her satır bir ders: Dönem | Tarih | Başlama | Bitiş | Konu | Dilim/AD | Yer)
ile derlenmiş events listesinin iki yönlü karşılaştırması. Derleyicinin kodunu kullanmaz.

Kaynak satırı -> derlenmiş ders: aynı gün, saat aralığını kapsayan bir ders var mı; tam eşleşende konu tutuyor mu.
Derlenmiş ders -> kaynak: aynı gün, saatleri kesişen bir kaynak satırı var mı.
Ayrıca: tarihi okunamayan satırlar, bitişi başlangıcından önce olan satırlar.

Kullanım: python3 tools/denetim/ders_satir.py --kaynak <data+cache kökü> --cikti <derlenmiş json klasörü> [--json]
"""
import argparse, datetime as dt, json, os, re, sys, unicodedata

import openpyxl

AYLAR = {"ocak": 1, "şubat": 2, "mart": 3, "nisan": 4, "mayıs": 5, "haziran": 6, "temmuz": 7, "ağustos": 8,
         "eylül": 9, "ekim": 10, "kasım": 11, "aralık": 12,
         "january": 1, "february": 2, "march": 3, "april": 4, "may": 5, "june": 6, "july": 7, "august": 8,
         "september": 9, "october": 10, "november": 11, "december": 12}

KAYNAKLAR = [  # (dönem dosyası, kaynak, sayfa deseni, olaydaki grup etiketi)
    ("data.json", ("data", "ders.xlsx"), None, None),
    ("d2.json", ("cache", "d2_ders.json"), None, None),
    ("d3.json", ("cache", "d3_ders_A.json"), None, "A"),
    ("d3.json", ("cache", "d3_ders_B.json"), None, "B"),
    ("i1.json", ("cache", "i1_ders.xlsx"), r"CLASS", None),
    ("i2.json", ("cache", "i2_ders.json"), None, None),
    ("i3.json", ("cache", "i3_ders.json"), None, None),
]
BOS = {"SERBESTÇALIŞMA", "FREETIME", "SELFSTUDY", "ÖĞLEARASI", "LUNCHBREAK", "LUNCH"}


def low(s):
    return str(s).replace("I", "ı").replace("İ", "i").lower()


def norm(s):
    s = unicodedata.normalize("NFC", str(s or "")).replace("i", "İ").replace("ı", "I").upper()
    return re.sub(r"[^0-9A-ZÇĞİÖŞÜ]", "", s)


def tarih(v):
    if v is None or v == "":
        return None, ""
    if isinstance(v, dt.datetime):
        return v.date(), ""
    if isinstance(v, dt.date):
        return v, ""
    s = str(v).strip()
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", s)
    if m:
        return dt.date(*map(int, m.groups())), ""
    m = re.match(r"(\d{1,2})\s*[./]\s*(\d{1,2})\s*[./]\s*(\d{4})", s)
    if m:
        try:
            return dt.date(int(m.group(3)), int(m.group(2)), int(m.group(1))), ""
        except ValueError:
            return None, "geçersiz tarih"
    m = re.match(r"(\d{1,2})\s+([A-Za-zÇĞİÖŞÜçğıöşü]+)\s+(\d{4})", s)
    if m and low(m.group(2)) in AYLAR:
        try:
            return dt.date(int(m.group(3)), AYLAR[low(m.group(2))], int(m.group(1))), ""
        except ValueError:
            return None, "geçersiz tarih"
    if re.match(r"(?i)her hafta|every", s):
        return None, "haftalık"
    return None, "okunamadı"


def saat(v):
    if v is None or v == "":
        return None
    if isinstance(v, dt.time):
        return f"{v.hour:02d}:{v.minute:02d}"
    if isinstance(v, dt.datetime):
        return f"{v.hour:02d}:{v.minute:02d}"
    if isinstance(v, (int, float)) and 0 <= v < 1:
        m = round(v * 24 * 60)
        return f"{m // 60:02d}:{m % 60:02d}"
    m = re.match(r"(\d{1,2})\s*[:.]\s*(\d{2})", str(v).strip())
    return f"{int(m.group(1)):02d}:{m.group(2)}" if m else None


def oku(p, sayfa):
    if p.endswith(".json"):
        d = json.load(open(p, encoding="utf-8"))
        d = d if isinstance(d, dict) else {"S": d}
    else:
        wb = openpyxl.load_workbook(p, data_only=True)
        d = {ws.title: [list(r) for r in ws.iter_rows(values_only=True)] for ws in wb.worksheets}
    return [(ad, rows) for ad, rows in d.items() if not sayfa or re.search(sayfa, ad, re.I)]


def M(x):
    return int(x[:2]) * 60 + int(x[3:])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--kaynak", required=True)
    ap.add_argument("--cikti", required=True)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--ornek", type=int, default=6)
    a = ap.parse_args()
    rapor = {}
    for dosya, kp, sayfa, grup in KAYNAKLAR:
        p = os.path.join(a.kaynak, *kp)
        if not os.path.exists(p):
            continue
        ev = json.load(open(os.path.join(a.cikti, dosya), encoding="utf-8"))["events"]
        if grup:
            ev = [e for e in ev if grup in (e.get("g") or [grup])]
        for e in ev:
            if not e.get("s"):   # saatsiz (tatil gibi): bütün gün
                e["s"], e["e"] = "00:00", "23:59"
            if not e.get("e"):   # bitişi olmayan derlenmiş ders: kapsama için başlangıcı bitiş sayılır
                e["e"] = e["s"]
        gun = {}
        for e in ev:
            gun.setdefault(e["d"], []).append(e)
        r = rapor.setdefault(f"{dosya} ← {kp[1]}", {"satir": 0, "haftalik": 0, "tarih_okunamadi": [], "saat_yok": [],
                                                       "ters_saat": [], "kayip": [], "konu_farki": [], "kaynaksiz": []})
        kaynak_gun = {}
        for ad, rows in oku(p, sayfa):
            for i, row in enumerate(rows):
                row = list(row) + [None] * 8
                d, neden = tarih(row[1])
                if neden == "haftalık":
                    r["haftalik"] += 1
                    continue
                if d is None:
                    t = str(row[1] or "").strip()
                    if t and neden and not re.search(r"(?i)tarih|date|^$", t) and (saat(row[2]) or str(row[4] or "").strip()):
                        r["tarih_okunamadi"].append({"satir": i + 1, "deger": t[:40], "konu": str(row[4] or "")[:50]})
                    continue
                s, e = saat(row[2]), saat(row[3])
                konu = str(row[4] or "").strip()
                if not konu:
                    continue
                r["satir"] += 1
                if not s or not e:
                    r["saat_yok"].append({"satir": i + 1, "d": d.isoformat(), "s": s, "e": e, "konu": konu[:50]})
                    if not s:
                        s, e = "00:00", None
                if s and e and M(e) <= M(s):
                    r["ters_saat"].append({"satir": i + 1, "d": d.isoformat(), "s": s, "e": e, "konu": konu[:50]})
                kaynak_gun.setdefault(d.isoformat(), []).append((s, e or s, konu))
                es = gun.get(d.isoformat(), [])
                kap = [x for x in es if x["s"] <= s and (e is None or x["e"] >= e or M(e) <= M(s))]
                if not kap:
                    r["kayip"].append({"satir": i + 1, "d": d.isoformat(), "s": s, "e": e, "konu": konu[:60],
                                       "o_gun": sorted({(x["s"], x["e"], x["t"][:30]) for x in es})[:6]})
                    continue
                k0 = norm(konu.split(" / ")[0])[:14]
                if norm(konu)[:8] in {b[:8] for b in BOS} or any(b.startswith(norm(konu)[:8]) for b in BOS):
                    continue
                if not any(k0 and (k0 in norm(x["t"]) or norm(x["t"])[:14] in norm(konu)) for x in kap):
                    r["konu_farki"].append({"satir": i + 1, "d": d.isoformat(), "s": s, "kaynak": konu[:60],
                                            "derlenen": [x["t"][:60] for x in kap][:3]})
        for x in ev:
            ks = kaynak_gun.get(x["d"], [])
            if not any(M(s) < M(x["e"]) and M(x["s"]) < max(M(e), M(s) + 1) for s, e, _ in ks) and \
               not any(s == x["s"] for s, e, _ in ks):
                r["kaynaksiz"].append({"d": x["d"], "s": x["s"], "e": x["e"], "t": x["t"][:60], "k": x.get("k")})
    if a.json:
        print(json.dumps(rapor, ensure_ascii=False, indent=1))
        return
    kotu = False
    for ad, r in rapor.items():
        print(f"== {ad}: {r['satir']} tarihli satır, {r['haftalik']} haftalık; tarihi okunamayan {len(r['tarih_okunamadi'])}, "
              f"saati eksik {len(r['saat_yok'])}, ters saat {len(r['ters_saat'])}, derlemede yok {len(r['kayip'])}, "
              f"konu farkı {len(r['konu_farki'])}, kaynakta karşılığı yok {len(r['kaynaksiz'])}")
        for k in ("tarih_okunamadi", "saat_yok", "ters_saat", "kayip", "konu_farki", "kaynaksiz"):
            for x in r[k][:a.ornek]:
                print(f"   [{k}]", json.dumps(x, ensure_ascii=False))
        kotu |= bool(r["kayip"] or r["tarih_okunamadi"] or r["ters_saat"])
    sys.exit(1 if kotu else 0)


if __name__ == "__main__":
    main()
