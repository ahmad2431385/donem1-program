"""İngilizce Tıp Dönem 1: öğrenci listesi (büyük grup İ1/İ2, genel alt grup i1–i3), ders programı ('CLASS 1'; 'HER HAFTA'
satırları haftalık online dersler), uygulama (beceri) tablosu, PDÖ grup listesi ('1.GRUP' … '8.GRUP'), amfi.

Uygulama tablosu düzeni: blok blok ('INTRODUCTION TO MEDICINE', 'MOLECULAR BASIS OF LIFE', 'CELL', 'TISSUE', 'MOVEMENT');
blok adı satırının altında başlık ('Uygulama Tarihi | Saat | Tıbbi Biyoloji | … | Öğrenme (Prof.Dr. …) | …'), sonra her
satırda bir oturum (tarih, saat) ve hücrelerde grup: 'İ1', 'i2', 'İ1 ve İ3', 'Tüm Gruplar Telafi', 'Telafi a1 Grubu'.
Bir uygulamanın sütununda (tüm bloklarda) 3 numaralı grup yazılıysa o uygulama alt gruplarla (i1–i3) yapılıyordur:
o sütundaki 'İ1' / 'i1' alt grup i1 okunur; 3 yoksa genel gruptur (büyük/küçük harf fark etmez). Listede olmayan grup
('i4') kimseye bağlanmaz; o uygulamanın kayıtlarına "teyit et" notu düşülür. MOVEMENT bloğundaki Anatomi tarihleri
ders programında bütün sınıfa ayrıca yazılı olduğu için okunmaz. 'Telafi a1 Grubu' Türkçe Tıp PDÖ telafi listesinin
alt grubudur, burada okunmaz.
"""
import re
from collections import Counter

from .common import cell, clean, low, up, parse_date, parse_time, time_range, en_title, amfi_rows, KaynakHatasi, BIYOKIMYA_YER
from .e2 import students, program
from .eng import HARF, birlestir, ekle_not, dilim_duzelt, pdo_listesi, amfi_etiket

TOKT = re.compile(rf"(?<![{HARF}0-9])[İIi]\s*-?\s*([1-9])(?![0-9])")
UNVAN = re.compile(r"\(?\s*\b(?:Prof|Doç|Dr|Öğr|Uzm|Arş)\s*\.")
GUN = ["PAZARTESİ", "SALI", "ÇARŞAMBA", "PERŞEMBE", "CUMA", "CUMARTESİ", "PAZAR"]
GENEL_KELIME = {"temel", "tıbbi", "genel", "uygulama", "uygulaması"}


def _anahtar(s):
    return re.sub(r"[^a-zçğıöşü]", "", low(s))


def _ayir(v):
    """'Öğrenme (Prof.Dr. Zeynep SOLAKOĞLU)' -> ('Öğrenme', 'Prof.Dr. Zeynep SOLAKOĞLU')"""
    v = clean(v)
    m = UNVAN.search(v)
    if m and m.start() > 0:
        return v[:m.start()].strip(" -–:("), v[m.start():].strip(" ()")
    return v.strip(" -–:"), ""


def _kat(y):
    m = re.search(r"(-?\d)\s*\.\s*kat|kat\s*:\s*(-?\d)", low(y))
    return (m.group(1) or m.group(2)) if m else None


def yerler(grid, warn):
    """Tablonun üstündeki 'Uygulama Salon Bilgileri' ('Histoloji : Temel Bilimler -2. kat') ve 'Beceri Laboratuarı Uygulama
    Yerleri' ('1) Öğrenme | Amfi Programına bakınız.') -> {anahtar: (ad, yer, eğitici)}"""
    out = {}
    for r in grid[:40]:
        a = cell(r, 0)
        if low(a).startswith("uygulama tarih"):
            break
        if ":" in a and not low(a).startswith("uygulama salon"):
            ad, yer = [clean(x) for x in a.split(":", 1)]
        elif re.match(r"^\d+\)\s*", a) and cell(r, 2):
            ad, yer = re.sub(r"^\d+\)\s*", "", a), cell(r, 2)
        else:
            continue
        hoca = ""
        m = re.match(r"^((?:Prof|Doç|Dr|Öğr|Uzm)\.?.*?)\s*\((.*)\)\s*$", yer)
        if m:
            hoca, yer = m.group(1).strip(), m.group(2).strip()
        if re.search(r"amfi program", low(yer)):
            yer = "Amfi programına bak"
        if _anahtar(ad) == "biyokimya":
            yer = BIYOKIMYA_YER   # tabloda "3. kat" yazıyor, doğrusu 2. kat (common.py)
        out[_anahtar(ad)] = (ad, yer.strip(" ()"), hoca)
    return out


def yer_bul(ad, Y):
    k = _anahtar(ad)
    if not k:
        return None
    if k in Y:
        return Y[k]
    aday = [(len(kk), v) for kk, v in Y.items() if kk and (kk in k or k in kk)]
    if aday:
        return max(aday, key=lambda x: x[0])[1]
    ilk = [w for w in re.findall(r"[a-zçğıöşü]+", low(ad)) if len(w) >= 4 and w not in GENEL_KELIME]
    for kk, v in Y.items():
        ilk2 = [w for w in re.findall(r"[a-zçğıöşü]+", low(v[0])) if len(w) >= 4 and w not in GENEL_KELIME]
        if ilk and ilk2 and ilk[0] == ilk2[0]:
            return v
    return None


def _hucre(v):
    """hücre -> (grup numaraları | ['*'] | None, telafi mi, Türkçe telafi alt grubu)"""
    U = up(v)
    tel = "TELAF" in U
    if "TÜM" in U or "ORTAK" in U:
        return ["*"], tel, None
    toks = TOKT.findall(v)
    m = re.search(r"(?<![a-zçğıöşü])([a-h])\s*([12])(?![0-9])", low(v))
    if tel and m and not toks:
        return None, tel, m.group(1) + m.group(2)
    if toks:
        return toks, tel, None
    if tel:
        return ["*"], tel, None
    return None, False, None


def beceri(grid, big, sub, Y, Y2, warn):
    """uygulama tablosu -> tablo kayıtları [{d, s, e, n, hoca, g, y, dl, not?}]"""
    basliklar = [i for i, r in enumerate(grid) if low(cell(r, 0)).startswith("uygulama tarih") and low(cell(r, 1)).startswith("saat")]
    if not basliklar:
        raise KaynakHatasi("uyg", "uygulama tablosunda 'Uygulama Tarihi | Saat' başlığı bulunamadı")
    ham = []   # (d, s, e, ad, hoca, dl, hücre)
    for bi, h in enumerate(basliklar):
        r, ust = grid[h], (grid[h - 1] if h else [])
        blok = cell(ust, 0)
        cols = {}
        for j in range(2, len(r)):
            v = cell(r, j)
            if not v or re.fullmatch(r"(?i)anatomi|saat|saati", v):
                continue   # MOVEMENT: Anatomi tarihleri ders programında var; 'Saat' anatomi saatlerinin sütunu
            ad, hoca = _ayir(v)
            dl = cell(ust, j) or blok
            cols[j] = (ad, hoca, en_title(dl) if dl == up(dl) else dl)
        son = basliklar[bi + 1] - 1 if bi + 1 < len(basliklar) else len(grid)
        for i in range(h + 1, son):
            rr = grid[i]
            c0 = cell(rr, 0)
            if re.match(r"(?i)uygulama sayısı|uygulama konu|not\s*:", c0):
                break
            d = parse_date(rr[0]) if rr and rr[0] not in (None, "") else None
            if not d:
                continue
            s, e = time_range(cell(rr, 1))
            if not s:
                if any(cell(rr, j) for j in cols):
                    warn.append(f"uygulama tablosu satır {i + 1}: saat okunamadı ({cell(rr, 1)[:20]})")
                continue
            ekstra = {j: cell(rr, j) for j in range(2, len(rr)) if j not in cols and cell(rr, j)}
            for j, (ad, hoca, dl) in cols.items():
                v = cell(rr, j)
                if v:
                    ham.append((d.isoformat(), s, e, ad, hoca, dl, v, i))
            if ekstra:
                # başlığı olmayan sütunlarda grup + uygulama adı ('İ1 Grubu' | 'Nabız Uygulaması')
                gr = [v for v in ekstra.values() if TOKT.search(v)]
                adlar = [v for v in ekstra.values() if not TOKT.search(v)]
                for v in gr:
                    ham.append((d.isoformat(), s, e, " ".join(adlar) or "Uygulama", "", blok and (en_title(blok) if blok == up(blok) else blok), v, i))
    # uygulama başına mod: sütununda 3 numaralı (ya da genel grupta olmayan) grup varsa alt grup
    tum = {}
    for d, s, e, ad, hoca, dl, v, i in ham:
        toks, _, _ = _hucre(v)
        if toks and toks != ["*"]:
            tum.setdefault(_anahtar(ad), set()).update(toks)
    alt = {k for k, ns in tum.items() if any(f"İ{n}" not in big for n in ns)}
    out, bilinmeyen = [], {}
    for d, s, e, ad, hoca, dl, v, i in ham:
        toks, tel, trtel = _hucre(v)
        if trtel:
            warn.append(f"uygulama tablosu {d} '{ad}': Türkçe telafi alt grubu ({trtel}) okunmadı")
            continue
        if not toks:
            warn.append(f"uygulama tablosu satır {i + 1} '{ad}': grup okunamadı ({v[:30]})")
            continue
        k = _anahtar(ad)
        if toks == ["*"]:
            g = ["*"]
        else:
            g = []
            for n in toks:
                t = (f"i{n}" if f"i{n}" in sub else None) if k in alt else (f"İ{n}" if f"İ{n}" in big else (f"i{n}" if f"i{n}" in sub else None))
                if t:
                    g.append(t)
                else:
                    bilinmeyen.setdefault(k, set()).add(n)
            if not g:
                continue
        yb = yer_bul(ad, Y)
        u = {"d": d, "s": s, "e": e, "n": ad, "hoca": hoca or (yb[2] if yb else ""), "g": sorted(set(g)),
             "y": yb[1] if yb else "", "dl": dl}
        if tel:
            ekle_not(u, "Telafi oturumu (tüm gruplar için).")
        yb2 = yer_bul(ad, Y2)
        if yb and yb2 and _kat(yb[1]) and _kat(yb2[1]) and _kat(yb[1]) != _kat(yb2[1]):
            ekle_not(u, f"Uygulama yeri iki belgede farklı yazılmış (uygulama tablosu: {yb[1]}; ders programı: {yb2[1]}). Teyit et.")
        out.append(u)
    for k, ns in bilinmeyen.items():
        hepsi = sorted(tum.get(k, set()))
        bil = ", ".join(f"i{n}" for n in sorted(ns))
        for u in out:
            if _anahtar(u["n"]) == k:
                ekle_not(u, f"Uygulama tablosunda bu uygulama {', '.join('i' + n for n in hepsi)} diye gruplara yazılmış; öğrenci "
                            f"listesinde {bil} grubu yok. Alt grubuna göre gösteriliyor; hangi oturuma katılacağını dönem "
                            "koordinatörlüğünden teyit et.")
        warn.append(f"uygulama tablosunda listede olmayan grup: {bil}")
    return out


def yalniz_tablo(ev, uy):
    """ders programıyla birleşmeyen tablo kaydı: o saatte programda bütün sınıfa ders yazılıysa "teyit et" notu
    (programda o saat boşsa ya da uygulama saati yazılıysa not gerekmez)"""
    for u in uy:
        if up(u["n"]) == "PDÖ":
            continue
        ders = [e for e in ev if e["d"] == u["d"] and e["s"] < u["e"] and u["s"] < e["e"] and not e.get("g") and not e.get("k")
                and not re.match(r"^(SERBEST|ÖĞLE|UYGULAMA|LABORATORY)", up(e["t"]))]
        if ders:
            ekle_not(u, "Ders programında bu saatte ders yazılı; bu oturum uygulama tablosundan alındı. "
                        "Hangisine katılacağını dönem koordinatörlüğünden teyit et.")


def haftalik(sheets):
    """'HER HAFTA PAZARTESİ | 17:00 | 18:00 | TURKISH LANGUAGE I / Öğr. Gör. … | | ONLİNE' -> [{wd, s, e, t, h, y}]"""
    out = []
    for grid in sheets.values():
        for r in grid:
            for j in range(min(3, len(r))):
                m = re.match(r"^HER\s+HAFTA\s+(\S+)", up(cell(r, j)))
                if m and m.group(1) in GUN:
                    t = cell(r, j + 3)
                    parts = re.split(r"\s*/\s*", t, maxsplit=1)
                    out.append({"wd": GUN.index(m.group(1)), "s": parse_time(cell(r, j + 1)), "e": parse_time(cell(r, j + 2)),
                                "t": parts[0], "h": parts[1] if len(parts) > 1 else "", "y": cell(r, j + 5)})
                    break
    # 'TURKISH LANGUAGE I' ile 'TURKISH LANGUAGE FOR FOREIGN STUDENTS I' (Atatürk İlkeleri de öyle) aynı dersin iki
    # şubesi: öğrenci yalnız kayıtlı olduğunu alır, hangisi olduğu kaynakta yok
    for w in out:
        if re.search(r"FOREIGN STUDENTS", w["t"], re.I) or any(re.sub(r"\s+FOR FOREIGN STUDENTS", "", o["t"], flags=re.I).rstrip(" I")
                                                                 == w["t"].rstrip(" I") and o is not w for o in out):
            w["not"] = ("Bu dersin Türk öğrenciler ve uluslararası öğrenciler (FOR INTERNATIONAL STUDENTS) için ayrı şubesi var; "
                        "yalnız kayıtlı olduğun şubeye katılırsın. Hangisi olduğunu OBS'den teyit et.")
    return out


def build(src):
    warn = []
    st = students(src["ogrenci"], warn)
    if not st:
        raise KaynakHatasi("ogrenci", "öğrenci listesi okunamadı ('Öğrenci No' başlığı yok)")
    big = sorted({t for v in st.values() for t in v if t.startswith("İ")})
    sub = sorted({t for v in st.values() for t in v if t.startswith("i")})
    ev = program(src["ders"], donem=1)
    weekly = haftalik(src["ders"])
    ugrid = next(iter(src["uyg"].values())) if isinstance(src["uyg"], dict) else src["uyg"]
    Y = yerler(ugrid, warn)
    ys = next((g for n, g in src["ders"].items() if "YER" in up(n)), None)
    Y2 = {}
    if ys:
        for r in ys:
            if cell(r, 0) and cell(r, 1) and ":" not in cell(r, 0):
                Y2[_anahtar(cell(r, 0))] = (cell(r, 0), cell(r, 1), "")
    uy = beceri(ugrid, set(big), set(sub), Y, Y2, warn)
    n_tablo = len(uy)

    data = {"v": 1, "donem": 1, "en": True, "events": [], "uyg": [], "amfi": [], "weekly": weekly,
            "groups": {"g": big, "a": sub}}
    # PDÖ grup listesi: öğrenciye 'pdo:3' etiketi; listede olup Dönem 1 listesinde olmayan (ör. dersi alttan alan)
    # öğrenci yalnız PDÖ listesindeki genel grubuyla eklenir ('kismi': hesabında teyit notu)
    n_pdo, pdo_g, pdo_ok = 0, {}, False
    if src.get("pdo"):
        try:
            pdo_g, ogr, genel = pdo_listesi(src["pdo"], warn, pdo_d2=False)
            eslesen = {no: g for no, g in ogr.items() if no in st}
            if len(eslesen) < 0.6 * len(st) or len(pdo_g) < 4:
                raise ValueError(f"PDÖ listesinden {len(eslesen)} öğrenci ve {len(pdo_g)} grup okundu")
            dl = Counter(u["dl"] for u in uy if up(u["n"]) == "PDÖ")
            for S in pdo_g.values():
                for x in S["ses"]:
                    gun = [u["dl"] for u in uy if up(u["n"]) == "PDÖ" and u["d"] == x["d"]]
                    if gun or dl:
                        x["dl"] = gun[0] if gun else dl.most_common(1)[0][0]
            for no, gs in ogr.items():
                if no in st:
                    st[no] = st[no] + [f"pdo:{g}" for g in gs]
                elif genel.get(no) in big:
                    st[no] = [genel[no]] + [f"pdo:{g}" for g in gs] + ["kismi"]
            kismi = sum(1 for v in st.values() if "kismi" in v)
            if kismi:
                warn.append(f"{kismi} numara yalnız PDÖ listesinde var (Dönem 1 İngilizce listesinde yok); genel grubuyla eklendi")
                data["teyit"] = [{"g": ["kismi"], "t": "Dönem 1 İngilizce öğrenci listesinde numaran yok; yalnız PDÖ listesinde varsın. "
                                  "Program PDÖ listesindeki genel grubuna göre gösteriliyor; alt grup uygulamaları gösterilmiyor. "
                                  "Hangi derslere ve uygulamalara katılacağını dönem koordinatörlüğünden teyit et."}]
            yok = [no for no in st if not any(t.startswith("pdo:") for t in st[no])]
            if yok:
                warn.append(f"{len(yok)} öğrenci PDÖ listesinde yok; tablodaki PDÖ saatinde teyit notu gösterilecek")
            data["pdoGroups"] = pdo_g
            n_pdo, pdo_ok = len(eslesen), True
        except Exception as ex:  # noqa: BLE001
            data["_pdo_hata"] = str(ex)[:200]
            warn.append("PDÖ listesi kullanılamadı: " + str(ex)[:160])
    if pdo_ok:
        for u in uy:
            if up(u["n"]) == "PDÖ":
                ekle_not(u, "PDÖ grup listesinde numaran yok. Hangi PDÖ grubunda olduğunu dönem koordinatörlüğünden teyit et.")
    ev, uy = birlestir(ev, uy, st, set(big), set(sub), warn)
    yalniz_tablo(ev, uy)
    week, am = amfi_rows(src["amfi"], 1, warn=warn, dil="en")
    amfi_etiket(am, set(big), set(sub), set(pdo_g))
    for e in ev:
        for k in ("h", "ad", "y", "dl"):
            if not e.get(k):
                e.pop(k, None)
    gunler = sorted(e["d"] for e in ev if e.get("k") not in ("exam",) and not up(e["t"]).startswith(("SERBEST", "ÖĞLE"))
                    and "TATİL" not in up(e["t"]) and "BAYRAM" not in up(e["t"]))
    if gunler:
        data["term"] = {"b": gunler[0], "e": gunler[-1]}
    data.update({"amfiWeek": week, "events": ev, "uyg": uy, "amfi": am})
    dilim_duzelt(data)
    bilinmeyen = sorted({g for e in ev for g in e.get("g", []) if g not in big and g not in sub})
    if bilinmeyen:
        warn.append("programda öğrenci listesinde olmayan grup etiketleri: " + ", ".join(bilinmeyen))
    stats = {"students": len(st), "events": len(ev), "uyg": len(uy), "tablo": n_tablo, "amfi": len(am), "pdo": n_pdo,
             "weekly": len(weekly), "groups": len(big) + len(sub)}
    # İngilizce Dönem 1: ~80 öğrenci, ~1150 ders satırı, 2 genel + 3 alt grup, ~120 uygulama tablosu kaydı (çoğu ders
    # programındaki satırla birleşir; 'uyg' birleşmeyenler)
    need = {"students": 55, "events": 900, "tablo": 80, "groups": 5}
    return data, st, stats, need, warn
