#!/usr/bin/env python3
"""Bağımsız uçtan uca denetim: Dönem 4–5 (Türkçe ve İngilizce) haftalık grup programı ızgaraları -> arayüzde öğrencinin gördüğü gün.

Kaynak: d4_ders.xlsx (B/C/D GRUBU), d5_ders.xlsx (5B…5G), i4_ders.xlsx (TIME TABLE), i5_ders.xlsx (TIMETABLE).
Arayüz: test/arayuz_dokum.mjs çıktısı (her öğrenci kaydı için tarayıcıda çizilen günler).

Her dolu hücre için: hücrenin satırındaki grup (B, B1, B2-2, D1 …) hangi öğrenci kayıtlarını kapsıyorsa, o kayıtların o günkü
listesinde saat aralığı kesişen ve konusu hücredeki yazıyla tutan bir satır var mı. Derleyicinin kodunu kullanmaz.

Kullanım: python3 tools/denetim/izgara.py --kaynak <cache klasörünü içeren kök> --dokum <arayuz_dokum çıktısı> [--json]
"""
import argparse, datetime as dt, json, os, re, sys, unicodedata

import openpyxl

KAYNAK = [("4", "d4_ders.xlsx", r"GRUBU"), ("5", "d5_ders.xlsx", r"^5\s*[A-H]$"),
          ("i4", "i4_ders.xlsx", r"TIME\s*TABLE"), ("i5", "i5_ders.xlsx", r"TIME\s*TABLE")]
BOS = re.compile(r"^(SERBESTÇALIŞMA|FREETIME|SELFSTUDY|ÖĞLETATİLİ|ÖĞLEARASI|LUNCHBREAK|LUNCH|(MAKEUP)?EXAMWEEK|SINAVHAFTASI)$")


def norm(s):
    s = unicodedata.normalize("NFC", str(s or "")).replace("i", "İ").replace("ı", "I").upper()
    return re.sub(r"[^0-9A-ZÇĞİÖŞÜ]", "", s)


def M(x):
    return int(x[:2]) * 60 + int(x[3:]) if x else None


def aralik(v):
    m = re.match(r"\s*(\d{1,2})[:.](\d{2})\s*-\s*(\d{1,2})[:.](\d{2})", str(v or ""))
    return (f"{int(m.group(1)):02d}:{m.group(2)}", f"{int(m.group(3)):02d}:{m.group(4)}") if m else None


def tarih(v):
    if isinstance(v, dt.datetime):
        return v.date().isoformat()
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", str(v or ""))
    return m.group(0) if m else None


def bloklar(ws):
    rows = [list(r) for r in ws.iter_rows(values_only=True)]
    merged = {}
    for rng in ws.merged_cells.ranges:
        v = ws.cell(rng.min_row, rng.min_col).value
        for r in range(rng.min_row, rng.max_row + 1):
            for c in range(rng.min_col, rng.max_col + 1):
                merged[(r - 1, c - 1)] = v
    val = lambda i, j: merged.get((i, j), rows[i][j] if j < len(rows[i]) else None)  # noqa: E731
    gunler, son_saat, blok = None, None, -1
    for i, r in enumerate(rows):
        ts = [tarih(val(i, j)) for j in range(2, 7)]
        if sum(1 for t in ts if t) >= 3:   # hafta başlığı: tarih satırı ("N. Hafta" yazısı bazen alt satırda)
            gunler, son_saat, blok = ts, None, i
            continue
        if not gunler:
            continue
        if (i, 0) in merged and (i, 2) in merged and merged[(i, 0)] == merged[(i, 2)]:
            continue   # satır boyu birleşik başlık (dilim adı)
        a = aralik(val(i, 0))
        g = str(val(i, 1) or "").strip()
        if a:
            son_saat = a
        elif g and son_saat and (i, 0) in merged:
            a = son_saat   # saat hücresi birleştirilmiş: üstteki saat
        if not a:
            continue   # saati yazılmamış satır (derleyici bunları "saat kaynakta yok" notuyla gösterir)
        for j, d in enumerate(gunler):
            if not d:
                continue
            t = str(val(i, j + 2) or "").strip()
            if t:
                yield i + 1, d, a, g, t, blok


def kapsar(donem, sayfa_harf, g, rec, uclu):
    G = (g or sayfa_harf or "").upper().replace("İ", "I")
    if sayfa_harf and re.fullmatch(r"[A-H]", G) and G != sayfa_harf:
        G = sayfa_harf   # grubun kendi sayfasında başka harf (ör. 5D sayfasında 'B'): kaynak yazım hatası, sayfa esas
    parcalar = [p for p in re.split(r"[\s,+/&]+|\bVE\b", G) if p]
    if not parcalar:
        if not sayfa_harf:   # İngilizce: tek grup, boş grup hücresi herkes içindir
            return True
        parcalar = [sayfa_harf]
    for p in parcalar:
        if re.fullmatch(r"[A-H]", p):
            if rec[0] == p:
                return True
        elif donem in ("5", "i5") and re.fullmatch(r"[A-H]\d", p):
            if (("3:" if uclu else "2:") + p) in rec:
                return True
        elif p in rec:
            return True
    return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--kaynak", required=True)
    ap.add_argument("--dokum", required=True)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--ornek", type=int, default=8)
    a = ap.parse_args()
    dokum = json.load(open(a.dokum, encoding="utf-8"))
    bas, son = dokum.get("tarih", ["0000", "9999"])
    kayit = {}
    for r in dokum["kayitlar"]:
        kayit.setdefault(r["k"], []).append(r)
    rapor = {}
    for donem, f, sayfa_re in KAYNAK:
        p = os.path.join(a.kaynak, "cache", f)
        if not os.path.exists(p):
            continue
        wb = openpyxl.load_workbook(p, data_only=True)
        for ws in wb.worksheets:
            if not re.search(sayfa_re, ws.title, re.I):
                continue
            m = re.search(r"([A-H])\s*(?:GRUBU)?\s*$", ws.title)
            harf = m.group(1) if m and donem in ("4", "5") else ""
            R = rapor[f"{donem} · {f} · {ws.title}"] = {"hucre": 0, "kayitsiz": [], "eksik": [], "konu_farki": [], "ok": 0}
            hucreler = list(bloklar(ws))
            # Dönem 5: haftanın bloğunda D3 satırı varsa o bloktaki D1, D2, D3 üçlü gruptur
            blok_gr = {}
            for satir, d, (s, e), g, t, b in hucreler:
                blok_gr.setdefault(b, set()).add(g.upper())
            for satir, d, (s, e), g, t, b in hucreler:
                if not (bas <= d <= son):
                    continue
                R["hucre"] += 1
                uclu = any(re.fullmatch(r"[A-H]3", x) for x in blok_gr[b])
                hedef = [r for r in kayit.get(donem, []) if kapsar(donem, harf, g, r["rec"], uclu)]
                if not hedef:
                    R["kayitsiz"].append({"satir": satir, "d": d, "s": s, "g": g, "t": t[:50]})
                    continue
                nt = norm(t)
                for r in hedef:
                    items = [x for x in r["gun"].get(d, []) if x.get("s") and M(x["s"]) < M(e) and M(s) < M(x.get("e") or x["s"]) + 1]
                    if not items:
                        R["eksik"].append({"satir": satir, "d": d, "s": s, "e": e, "g": g, "t": t[:60], "rec": r["rec"],
                                           "o_gun": [(x.get("s"), x.get("e"), (x.get("title") or "")[:30]) for x in r["gun"].get(d, [])][:8]})
                        continue
                    if BOS.match(nt):
                        R["ok"] += 1
                        continue
                    ok = any(nt[:10] in norm(x.get("title")) + norm(x.get("sub")) or norm(x.get("title"))[:10] in nt for x in items)
                    if ok:
                        R["ok"] += 1
                    else:
                        R["konu_farki"].append({"satir": satir, "d": d, "s": s, "g": g, "kaynak": t[:60], "rec": r["rec"],
                                                "arayuz": [(x.get("s"), x.get("e"), (x.get("title") or "")[:50]) for x in items][:4]})
    if a.json:
        print(json.dumps(rapor, ensure_ascii=False, indent=1))
        return
    kotu = False
    for ad, R in rapor.items():
        print(f"== {ad}: {R['hucre']} hücre, {R['ok']} öğrenci-hücre tuttu; kapsadığı kayıt yok {len(R['kayitsiz'])}, "
              f"arayüzde saat boş {len(R['eksik'])}, konu farkı {len(R['konu_farki'])}")
        for k in ("kayitsiz", "eksik", "konu_farki"):
            for x in R[k][:a.ornek]:
                print(f"   [{k}]", json.dumps(x, ensure_ascii=False))
        kotu |= bool(R["eksik"] or R["konu_farki"])
    sys.exit(1 if kotu else 0)


if __name__ == "__main__":
    main()
