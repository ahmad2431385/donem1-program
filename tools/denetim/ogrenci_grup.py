#!/usr/bin/env python3
"""Bağımsız denetim: öğrenci listeleri -> ogr.json grupları.

Derleyicinin (build.py, multi/*.py) kodunu KULLANMAZ: her listeyi openpyxl / JSON ızgarası olarak kendisi okur,
grup sütunlarını kaynakta göründüğü gibi (birleştirilmiş ya da boş bırakılmış hücreleri yukarıdan doldurarak)
yorumlar, numaranın karmasını hesaplar ve ogr.json'daki kayıtla karşılaştırır.

Çıktıda öğrenci numarası ya da adı yazılmaz; yalnız sayılar ve numaranın son 3 hanesi.

Kullanım: python3 tools/denetim/ogrenci_grup.py --kaynak <data+cache kökü> --ogr out/ogr.json [--d1 data.json]
Çıkış kodu: 0 tutarlı, 1 fark var, 2 okunamadı.
"""
import argparse, hashlib, json, os, re, sys
from concurrent.futures import ProcessPoolExecutor

import openpyxl


def no10(v):
    if v is None:
        return ""
    if isinstance(v, float):
        v = int(v)
    s = re.sub(r"\D", "", re.sub(r"\.0$", "", str(v).strip()))
    return s.zfill(10) if 8 <= len(s) <= 11 else ""


def U(s):
    return str(s or "").replace("i", "İ").upper().strip() if s is not None else ""


def xlsx_sheets(p):
    wb = openpyxl.load_workbook(p, data_only=True)
    out = {}
    for ws in wb.worksheets:
        rows = [list(r) for r in ws.iter_rows(values_only=True)]
        merged = set()
        for rng in ws.merged_cells.ranges:
            for r in range(rng.min_row, rng.max_row + 1):
                for c in range(rng.min_col, rng.max_col + 1):
                    if (r, c) != (rng.min_row, rng.min_col):
                        merged.add((r - 1, c - 1))
        out[ws.title] = (rows, merged)
    return out


def json_sheets(p):
    d = json.load(open(p, encoding="utf-8"))
    if isinstance(d, list):
        d = {"Sayfa1": d}
    return {k: (v, None) for k, v in d.items()}


def oku(p):
    return json_sheets(p) if p.endswith(".json") else xlsx_sheets(p)


def satirlar(p, no_col, grup_cols, sayfa=None, dolu=None, yeni_blok_bos=None):
    """(numara, [grup değerleri], {sütun: 'birleşik'|'boş'} yukarıdan doldurulanlar) üretir."""
    yeni_blok_bos = yeni_blok_bos or {}
    for ad, (rows, merged) in oku(p).items():
        if sayfa and not re.search(sayfa, ad):
            continue
        son = {c: "" for c in grup_cols}
        for i, r in enumerate(rows):
            no = no10(r[no_col]) if len(r) > no_col else ""
            nasil = {}
            for c in grup_cols:
                v = r[c] if len(r) > c else None
                v = "" if v is None else str(v).strip()
                if merged is None:
                    # Google E-Tablolar ızgarası: birleştirilmiş hücreler indirmede zaten dolduruluyor; boş hücre gerçekten boştur
                    son[c] = v if v and not (dolu and not re.fullmatch(dolu[c], U(v))) else ""
                elif v and not (dolu and not re.fullmatch(dolu[c], U(v))):
                    son[c] = v
                elif no:
                    nasil[c] = "birleşik" if (i, c) in merged else "boş"
                    if nasil[c] == "boş" and v == "" and c in yeni_blok_bos and r[yeni_blok_bos[c]] not in (None, ""):
                        son[c] = ""   # aynı satırda üst sütun yeni bir değer başlatmış: alt sütundaki eski değer taşınmaz
            if no:
                yield no, [son[c] for c in grup_cols], nasil


def H(args):
    no, salt, it = args
    return no, hashlib.pbkdf2_hmac("sha256", no.encode(), bytes.fromhex(salt), it).hex()[:24]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--kaynak", required=True, help="data/ ve cache/ klasörlerini içeren kök")
    ap.add_argument("--ogr", required=True)
    ap.add_argument("--d1", help="data.json (Dönem 1 kayıtları ogr.json'da yoksa buradan)")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    K = lambda *p: os.path.join(a.kaynak, *p)  # noqa: E731
    ogr = json.load(open(a.ogr, encoding="utf-8"))
    sk = ogr["sk"]
    kdf = ogr["kdf"]

    # dönem -> {no: (beklenen etiketler, doldurma notu)}
    bek = {}
    def ekle(d, no, tags, nasil):
        bek.setdefault(d, {})[no] = (tags, nasil)

    pdo1 = {no: U(g) for no, (g,), n in satirlar(K("data", "pdo.xlsx"), 2, [1], dolu={1: r"[A-H]\d"})} \
        if os.path.exists(K("data", "pdo.xlsx")) else {}
    for no, (g, alt), n in satirlar(K("data", "ogrenci.xlsx"), 2, [0, 1], dolu={0: r"[A-H]", 1: r"[A-H]\d+"}):
        ekle("1", no, {0: U(g), 1: U(alt), 2: pdo1.get(no, "")}, n)
    for no, p in pdo1.items():   # PDÖ listesinde olup öğrenci listesinde olmayan (dersi alttan alan): [grup, None, PDÖ, 1]
        if no not in bek.get("1", {}):
            ekle("1", no, {0: p[:1], 1: "", 2: p, 3: 1}, {})
    for no, (g, alt), n in satirlar(K("cache", "d2_ogrenci.json"), 2, [0, 1], dolu={0: r"[A-H]", 1: r"[A-H]\d+"}):
        ekle("2", no, {0: U(g), 1: alt.strip().lower()}, n)
    mp = {}
    for no, (g,), n in satirlar(K("cache", "d3_mikpat_liste.xlsx"), 0, [3], dolu={3: r"[A-H]\d+"}):
        mp[no] = U(g)
    mp_en = {}
    p = K("cache", "i3_mikpat_liste_en.xlsx")
    if os.path.exists(p):
        for no, (g,), n in satirlar(p, 0, [3], dolu={3: r"[A-H]\d+"}):
            mp_en[no] = U(g)
    for no, (g, alt), n in satirlar(K("cache", "d3_ogrenci.json"), 0, [3, 4], dolu={3: r"[A-H] GRUBU", 4: r"[A-H]\d+"}):
        t = {0: U(g)[:1], 1: U(alt)}
        if no.startswith("0102"):   # İngilizce Tıp: Türkçe Dönem 3 listesinde; hem 'i3' hem '3' kaydı olur (girişte seçer)
            ekle("i3", no, dict(t, mp=mp_en.get(no) or mp.get(no)), n)
        ekle("3", no, dict(t, mp=mp.get(no)), n)
    for d, f in (("4", "d4_ogrenci.xlsx"), ("i4", "i4_ogrenci.xlsx")):
        for no, (g1, g2, g4), n in satirlar(K("cache", f), 3, [0, 1, 2], dolu={0: r"[A-H]", 1: r"[A-H]\d", 2: r"[A-H]\d-\d"}):
            ekle(d, no, {0: U(g1), 1: U(g2), 2: U(g4)}, n)
    for no, (g1, g2, g3), n in satirlar(K("cache", "d5_ogrenci.xlsx"), 3, [0, 1, 2], dolu={0: r"[A-H]\d?", 1: r"[A-H]\d", 2: r"[A-H]\d"},
                                        yeni_blok_bos={1: 0}):
        if not g2 and re.fullmatch(r"[A-H]\d", U(g1)):
            g2 = g1   # kaynakta ikili grup, grup sütununa yazılmış ('E1') ve ikili sütunu boş
        ekle("5", no, {0: U(g1)[:1], 1: "2:" + U(g2) if g2 else "", 2: "3:" + U(g3) if g3 else ""}, n)
    for no, (g2, g3), n in satirlar(K("cache", "i5_ogrenci.xlsx"), 2, [0, 1], dolu={0: r"[A-H]\d", 1: r"[A-H]\d"}):
        ekle("i5", no, {0: U(g2)[:1], 1: "2:" + U(g2), 2: "3:" + U(g3)}, n)
    for d, f in (("6", "d6_ogrenci.xlsx"), ("i6", "i6_ogrenci.xlsx")):
        for no, (g1, g2, g4), n in satirlar(K("cache", f), 4, [0, 1, 2], dolu={0: r"[A-H]\d", 1: r"[A-H]\d-\d", 2: r"[A-H]\d-\d[A-Z]"}):
            ekle(d, no, {0: U(g1), 1: U(g2), 2: U(g4)}, n)
    for no, (g, alt), n in satirlar(K("cache", "i1_ogrenci.xlsx"), 2, [0, 1], sayfa="Sayfa2", dolu={0: r"İ\d", 1: r"İ\d+"}):
        ekle("i1", no, {0: U(g), 1: alt.strip().replace("İ", "i").lower()}, n)
    for no, (g, alt), n in satirlar(K("cache", "i2_ogrenci.xlsx"), 2, [0, 1], dolu={0: r"İ\d", 1: r"İ\d+"}):
        ekle("i2", no, {0: U(g), 1: alt.strip().replace("İ", "i").lower()}, n)

    # PDÖ grup listeleri (bloklar hâlinde; her blokta 'Numara' / 'Öğrenci No' başlıklı satır): numara -> {grup etiketi}
    pdo = {}
    def pdo_oku(d, f, etiket):
        if not os.path.exists(f):
            return
        for _, (rows, _m) in oku(f).items():
            nc = gc = None
            G = ""
            for r in rows:
                hs = [str(x or "").strip().lower() for x in r[:6]]
                j = next((j for j, h in enumerate(hs) if h in ("numara", "öğrenci no")), None)
                if j is not None:
                    nc, G = j, ""
                    gc = next((k for k in range(j) if "pdö" in hs[k]), None)
                    if gc is None:
                        gc = next((k for k in range(j - 1, -1, -1) if "grup" in hs[k]), 0)
                    continue
                if nc is None:
                    continue
                e = etiket(str(r[gc] or "").strip())
                if e:
                    G = e
                no = no10(r[nc] if len(r) > nc else None)
                if no and G:
                    pdo.setdefault(d, {}).setdefault(no, set()).add(G)
    pdo_oku("2", K("cache", "d2_pdo.xlsx"), lambda v: "pdo:" + v.lower() if re.fullmatch(r"[a-hA-H][1-9]", v) else "")
    pdo_oku("i1", K("cache", "i1_pdo.xlsx"), lambda v: (lambda m: "pdo:" + str(int(m.group(1))) if m else "")(re.fullmatch(r"(\d{1,2})\s*\.?\s*GRUP\w*", U(v))))
    pdo_oku("i2", K("cache", "i2_pdo.xlsx"), lambda v: (lambda m: "pdo:İ" + m.group(1) if m else "")(re.fullmatch(r"[İIi]\s*-?\s*([1-9])", v)))
    # Dönem 2 PDÖ telafi listesi: Türkçe/İngilizce ve üst dönemler birlikte; öğrencinin Dönem 6 dışındaki her kaydında olmalı
    ana = {d: set(v) for d, v in bek.items()}
    pdo_oku("telafi", K("cache", "d2_pdo_telafi.xlsx"), lambda v: "pdotel:" + v.upper() if re.fullmatch(r"[a-hA-H][1-9]", v) else "")
    tel = pdo.pop("telafi", {})
    kayitsiz = [no for no in tel if not any(no in v for v in ana.values())]
    if kayitsiz:
        print(f"PDÖ telafi listesinde olup hiçbir öğrenci listesinde olmayan: {len(kayitsiz)}")
    for d in ana:
        if d not in ("1", "6", "i6"):
            for no in ana[d]:
                bek[d][no][0]["tel"] = sorted(tel.get(no, ()))
    for d, uyeler in pdo.items():
        for no, gs in uyeler.items():
            if no in bek.get(d, {}):
                bek[d][no][0]["pdo"] = sorted(gs)
            else:   # PDÖ listesinde olup öğrenci listesinde olmayan
                bek.setdefault(d, {})[no] = ({"pdo": sorted(gs), "kismi": True}, {})

    numaralar = sorted({no for d in bek.values() for no in d})
    with ProcessPoolExecutor() as ex:
        HM = dict(ex.map(H, [(no, kdf["salt"], kdf["iter"]) for no in numaralar], chunksize=16))

    d1 = json.load(open(a.d1, encoding="utf-8"))["sk"] if a.d1 else {}
    sonuc = {}
    aciklanan = set()
    for d, liste in sorted(bek.items()):
        r = sonuc[d] = {"liste": len(liste), "kayit_yok": [], "grup_farki": [], "dolduruldu": {}, "uyusan": 0}
        for no, (t, nasil) in liste.items():
            h = HM[no]
            aciklanan.add((h, d))
            rec = sk.get(h, {}).get(d)
            if rec is None and d == "1":
                rec = d1.get(h)
            for c, how in nasil.items():
                r["dolduruldu"][how] = r["dolduruldu"].get(how, 0) + 1
            if rec is None:
                r["kayit_yok"].append({"no": "…" + no[-3:], "beklenen": t, "doldurma": nasil})
                continue
            fark = []
            for k, v in t.items():
                if k == "kismi":
                    continue
                if k == "pdo":
                    have = sorted(x for x in rec if isinstance(x, str) and x.startswith("pdo:"))
                    if have != v:
                        fark.append(("pdo", v, have))
                    continue
                if k == "tel":
                    have = sorted(x for x in rec if isinstance(x, str) and x.startswith("pdotel:"))
                    if have != v:
                        fark.append(("tel", v, have))
                    continue
                if k == 1 and v == "" and d == "2":   # alt grubu boş: kayıtta alt grup etiketi olmamalı
                    if any(re.fullmatch(r"[a-h]\d", x) for x in rec if isinstance(x, str)):
                        fark.append((1, "", rec))
                    continue
                if k == "mp":
                    have = [x for x in rec if isinstance(x, str) and x.startswith("mp:")]
                    want = ["mp:" + v] if v else []
                    if have != want:
                        fark.append(("mp", want, have))
                elif v != "" and (k >= len(rec) or rec[k] != v):
                    fark.append((k, v, rec[k] if k < len(rec) else None))
                elif not v and k < len(rec) and rec[k]:
                    fark.append((k, "", rec[k]))
            if fark:
                r["grup_farki"].append({"no": "…" + no[-3:], "fark": fark, "kayit": rec, "doldurma": nasil})
            else:
                r["uyusan"] += 1
    fazla = {}
    for h, recs in sk.items():
        for d in recs:
            if (h, d) not in aciklanan:
                fazla[d] = fazla.get(d, 0) + 1
    rapor = {"donem": sonuc, "listede_olmayan_kayit": fazla, "karma": len(sk)}
    if a.json:
        print(json.dumps(rapor, ensure_ascii=False, indent=1))
    else:
        for d, r in sonuc.items():
            print(f"Dönem {d}: liste {r['liste']}, uyuşan {r['uyusan']}, kaydı yok {len(r['kayit_yok'])}, "
                  f"grup farkı {len(r['grup_farki'])}, yukarıdan doldurulan hücre {r['dolduruldu']}")
            for x in (r["kayit_yok"] + r["grup_farki"])[:8]:
                print("   ", json.dumps(x, ensure_ascii=False))
        print("ogr.json'da listede bulunmayan kayıtlar:", fazla)
    bad = any(r["kayit_yok"] or r["grup_farki"] for r in sonuc.values())
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
