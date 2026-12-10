"""Dönem 4 ve 5: her grubun haftalık ders/staj tablosu (sayfa başına bir grup).

Tablo düzeni: dilim başlığı · 'N. Hafta' satırı (Pazartesi–Cuma tarihleri) · saat satırları (1. sütun saat,
2. sütun hangi alt grubun satırı olduğu: 'B', 'B1', 'B2-1' …; boşsa bütün grup) · hücrelerde ders/uygulama.
Dönem 5'te 'B1' gibi etiketler o haftada 'B3' de geçiyorsa üçlü, geçmiyorsa ikili grubu gösterir.
"""
import datetime as dt
import json
import re
from .common import clean, up, parse_date, time_range, norm_no, amfi_rows, tr_title

SKIP = re.compile(r"^(SAAT|UYGULAMA GRUBU)$")


def _title(r):
    vals = [clean(x) for x in r if x is not None and clean(x)]
    if not vals or len(set(vals)) != 1:
        return None
    t = vals[0]
    if re.search(r"\d{1,2}[.:]\d{2}", t) or re.match(r"^\d+\.\s*HAFTA", up(t)) or up(t) in ("SAAT",):
        return None
    return t


def _date(v):
    """Hücre bir tarihse tarih (Excel tarihi ya da '14.06.2027' / '14 Haziran 2027' gibi yazı); değilse None."""
    if v is None:
        return None
    if isinstance(v, str) and not re.search(r"\d{1,2}[./]\d{1,2}[./]\d{2,4}|\d{4}-\d\d-\d\d|\d{1,2}\s+[A-Za-zÇĞİÖŞÜçğıöşü]+\s+\d{4}", v):
        return None
    try:
        return parse_date(v)
    except Exception:  # noqa: BLE001
        return None


def _plus(hm, mins):
    t = int(hm[:2]) * 60 + int(hm[3:]) + mins
    return f"{t // 60:02d}:{t % 60:02d}"


def weekly(grid, letter, donem, warn, sheet, baslik=None, uyg=r"UYGULAMA"):
    """baslik: dilim başlığı yazımı (İngilizce Tıp: en_title), uyg: uygulama satırını tanıyan ifade (İngilizce: PRACTICE)"""
    out, title, days, block = [], "", None, []
    last = None   # son saat satırı: (satır, (başlangıç, bitiş), alt grup)

    def flush():
        if not block:
            return
        three = donem == 5 and any(re.fullmatch(rf"{letter}3", b[2]) for b in block)
        for d, (s, e), sp, txt, *extra in block:
            if not sp or sp == letter:
                g = [letter]
            elif donem == 5 and re.fullmatch(rf"{letter}[123]", sp):
                g = [("3:" if three else "2:") + sp]
            else:
                g = [sp]
            t = clean(txt)
            konu, hoca = t, ""
            parts = re.split(r"\s*/\s*", t, maxsplit=1)
            if len(parts) == 2 and re.search(r"(Dr\.|Prof|Doç|Öğr|Uzm|Gör|DR\.|PROF|DOÇ)", parts[1]):
                konu, hoca = parts
            ev = {"d": d, "s": s, "e": e, "t": konu, "h": hoca, "dl": title, "ad": "", "y": "", "g": g}
            if extra:
                ev["not"] = extra[0]
            U = up(konu)
            if re.search(uyg, U) and "SINAV" not in U:
                ev["k"] = "uyg"
            elif U.startswith("ÖĞLE"):
                ev["k"] = "lunch"
            out.append(ev)
        block.clear()

    for r in grid:
        if not r:
            continue
        a = clean(r[0]) if r[0] is not None else ""
        t = _title(r)
        if t:
            flush()
            last = None
            title = baslik(t) if baslik else tr_title(re.sub(r"\s*DİLİMİ\s*$", " Dilimi", t))
            continue
        # hafta satırı: 'N. Hafta' + Pazartesi–Cuma tarihleri; bütünleme haftalarında ilk hücre boş, yalnız tarihler var
        dates = [_date(r[j]) if j < len(r) else None for j in range(2, 7)]
        if re.match(r"^\d+\s*\.\s*HAFTA", up(a)) or (not a and sum(1 for d in dates if d) >= 3):
            flush()
            last = None
            days = [d.isoformat() if d else None for d in dates]
            continue
        if not days or SKIP.match(up(a)):
            continue
        s, e = time_range(a)
        if not s:
            # Saat sütunu boş ama gün sütunlarında yeni ders var (kaynakta saat yazılmamış): ders kaybolmasın diye
            # bir önceki saat satırının hemen ardındaki saate (10 dk ara, aynı süre) konur ve not düşülür.
            # Üstteki hücreyle aynı metin (birleşik hücrenin devamı) yeni ders sayılmaz.
            if a or not last or not last[1][0] or not last[1][1]:
                continue
            prev_r, (ps, pe), psp = last
            new = [(j, r[j + 2]) for j in range(5) if days[j] and j + 2 < len(r) and r[j + 2] is not None and clean(r[j + 2])
                   and not (j + 2 < len(prev_r) and prev_r[j + 2] is not None and clean(prev_r[j + 2]) == clean(r[j + 2]))]
            if not new:
                continue
            dur = (int(pe[:2]) * 60 + int(pe[3:])) - (int(ps[:2]) * 60 + int(ps[3:]))
            s = _plus(pe, 10)
            e = _plus(s, dur)
            sp = up(clean(r[1])).replace(" ", "") if len(r) > 1 and r[1] is not None and clean(r[1]) else psp
            for j, v in new:
                block.append((days[j], (s, e), sp, v, "Saat kaynak programda yazılmamış; önceki dersin ardından olduğu varsayıldı"))
                warn.append(f"{sheet}: {days[j]} '{clean(v)[:30]}' saatsiz satırda; {s}-{e} varsayıldı")
            last = (r, (s, e), sp)
            continue
        sp = up(clean(r[1])) if len(r) > 1 and r[1] is not None else ""
        sp = sp.replace(" ", "")
        if sp and sp[0] != letter and re.fullmatch(r"[A-G](\d(-\d)?)?", sp):
            warn.append(f"{sheet}: '{sp}' etiketi {letter} grubunun sayfasında; {letter}{sp[1:]} sayıldı")
            sp = letter + sp[1:]
        for j in range(5):
            if not days[j]:
                continue
            v = r[j + 2] if j + 2 < len(r) else None
            if v is None or not clean(v):
                continue
            block.append((days[j], (s, e), sp, v))
        last = (r, (s, e), sp)
    flush()
    return out


def students4(sheets):
    out = {}
    for grid in sheets.values():
        for r in grid:
            no = norm_no(r[3]) if len(r) > 3 else ""
            g1, g2, g4 = (up(clean(r[i])) if r[i] is not None else "" for i in range(3))
            if no and re.fullmatch(r"[A-G]", g1):
                out[no] = [x for x in (g1, g2, g4) if x]
    return out


def students5(sheets):
    out = {}
    for grid in sheets.values():
        for r in grid:
            no = norm_no(r[3]) if len(r) > 3 else ""
            raw1 = up(clean(r[0])) if r[0] is not None else ""
            g1 = raw1[:1]
            g2 = up(clean(r[1])) if r[1] is not None else ""
            if not g2 and re.fullmatch(r"[A-G][12]", raw1):  # kaynakta grup sütununa ikili grup yazılmış (ör. 'E1')
                g2 = raw1
            g3 = up(clean(r[2])) if r[2] is not None else ""
            if no and re.fullmatch(r"[A-G]", g1):
                out[no] = [g1] + (["2:" + g2] if g2 else []) + (["3:" + g3] if g3 else [])
    return out


STOP = {"DÖNEM", "TÜRKÇE", "GRUBU", "UYGULAMA", "UYGULAMASI", "SINAV", "SINAVI", "DERSİ", "DİLİMİ", "DİLİM", "HAST", "HASTALIKLARI",
        "SAAT", "SALONU", "AMFİSİ", "ENTEGRE", "OTURUM"}
_W = lambda t: {w for w in re.findall(r"[A-ZÇĞİÖŞÜ]{4,}", up(t)) if w not in STOP}  # noqa: E731
_M = lambda x: int(x[:2]) * 60 + int(x[3:]) if x else None  # noqa: E731


# Dönem 4–5 haftalık programlarında bölümler çoğu zaman kısaltmayla yazılır ("GC-Klinik uygulama", "Ü-5. Mesane tümörü");
# amfi programında ise bölümün adı açık yazar ("DÖNEM 5 - GÖĞÜS CERRAHİSİ"). Grup yazmayan amfi satırı, aynı saatte
# aynı bölümün dersi olan gruba bağlanır.
# Kaynakta açıkça aynı dilim altında verilen bu ortak ders için ayrıca rotasyon eşlemesi gerekir.
ROTATION_HINTS = [
    (r"GÖĞÜS\s*KALP\s*DAMAR\s*CER", "Göğüs Hastalıkları Dilimi"),
]
DEPT = {
    "GC": r"GÖĞÜS\s*CERRAH", "GH": r"GÖĞÜS\s*HASTALIK", "N": r"(?<![A-ZÇĞİÖŞÜ])NÖROLOJİ", "PSK": r"(?<!ÇOCUK )(?<!ERGEN )PSİKİYATRİ",
    "HS": r"HALK\s*SAĞLI", "AVR": r"ANESTEZİ", "AT": r"ADLİ\s*TIP", "İHVKM": r"(ENFEKSİYON|İNFEKSİYON)", "FTR": r"FİZİKSEL\s*TIP|FİZİK\s*TEDAVİ\s*VE\s*REHAB",
    # Dönem 4–5 kaynaklarındaki kısaltmalar: etkinlik başlığı ve amfi başlığı aynı branşı farklı yazabilir.
    "ROM": r"ROMATOLOJ", "HEM": r"HEMATOLOJ", "END": r"ENDOKRİN", "NEF": r"NEFROLOJ",
    "GER": r"GERİATR", "GEH": r"GASTROENTEROLOJ", "FARMA": r"FARMAKOLOJ", "KARD": r"KARDİYOLOJ",
    "KVEDC": r"KALP.*DAMAR.*CERRAH", "TGEN": r"TIBBİ.*GENETİK", "CSVEH": r"ÇOCUK.*SAĞLIĞI",
    "KHVED": r"KADIN.*HASTALIKLARI.*DOĞUM", "KFVT": r"KLİNİK.*FARMAKOLOJ", "NRS": r"NÖROŞİR|BEYİN.*CERRAH",
    "ORT": r"ORTOPEDİ", "Ü": r"ÜROLOJİ", "D": r"DERMATOLOJİ", "PVRC": r"PLASTİK", "ÇP": r"ÇOCUK\s*(VE\s*ERGEN\s*)?(RUH|PSİK)",
    "GZH": r"GÖZ\s*HASTALIK", "KBB": r"(?<![A-ZÇĞİÖŞÜ])KBB(?![A-ZÇĞİÖŞÜ])|KULAK\s*BURUN", "NRŞ": r"NÖROŞİR|BEYİN\s*CERRAH",
    "AH": r"AİLE\s*HEKİM", "SHVHT": r"SUALTI", "ONK": r"ONKOLOJİ",
}
ABBR = {"PRVEC": "PVRC"}


def depts(t):
    U = up(t)
    out = {k for k, rx in DEPT.items() if re.search(rx, U)}
    m = re.match(r"^\s*([A-ZÇĞİÖŞÜ]{1,6})\b", U)   # baştaki kısaltma: "GC-…", "Ü-5.", "PRVEC UYGULAMA"
    if m:
        k = ABBR.get(m.group(1), m.group(1))
        if k in DEPT:
            out.add(k)
    return out


def subgroup_size(week_events, letter, amfi_title):
    """Dönem 5'te 2'li/3'lü alt grup yapısını aynı branşın haftalık kayıtlarından çıkar."""
    amfi_depts, amfi_words = depts(amfi_title), _W(amfi_title)
    rotation = next((dl for pattern, dl in ROTATION_HINTS if re.search(pattern, up(amfi_title))), None)
    tagged = []
    for e in week_events:
        group_tags = [str(t) for t in e.get("g", [])]
        if not any(re.fullmatch(rf"[23]:{letter}[1-3]", t) for t in group_tags):
            continue
        same_dept = bool(amfi_depts and amfi_depts & depts(e.get("t", "")))
        same_words = bool(amfi_words & _W(e.get("t", "")))
        same_rotation = bool(rotation and e.get("dl") == rotation)
        if same_dept or same_words or same_rotation:
            tagged.extend(t[:2] for t in group_tags if re.fullmatch(rf"[23]:{letter}[1-3]", t))
    # Branş adı eşleşmediyse, ancak haftanın tamamında tek bir alt grup sistemi varsa kullan.
    if not tagged:
        tagged = [
            str(t)[:2]
            for e in week_events for t in e.get("g", [])
            if re.fullmatch(rf"[23]:{letter}[1-3]", str(t))
        ]
    return set(tagged)


def amfi_tags(a, day_events, week_events, letters, donem, roster_tags):
    """Haftalık amfi satırının kime ait olduğu (sayfa salonu yalnız onlara gösterir).
    'C GRUBU' -> ['C'] · Dönem 4 'B1 GRUBU' -> ['B1'], 'B1-2 GRUBU' -> ['B1-2'] · Dönem 5 'E 2 GRUBU' -> o hafta üçlüyse ['3:E2'],
    değilse ['2:E2'] ('E-3' her zaman üçlü); alt grup ancak programda o saatte o alt gruba yazılmış ders varsa ·
    grup yazmıyorsa: aynı saatte adı aynı bölümü/sınavı anan dersi olan grup(lar) · hiçbiri: ['-'] (kimseye salon olarak gösterilmez)"""
    T = up(a["t"])
    m = re.search(r"(?<![A-ZÇĞİÖŞÜ])([A-H])\s*-?\s*(\d)?(?:\s*-\s*(\d))?\s*GRUBU", T)
    if not m and re.search(r"(?<![A-ZÇĞİÖŞÜ])GRUBU", T):
        # alt grup bölümden sonra yazılmış: 'DÖNEM 5 GRUBU - İÇ HASTALIKLARI- D - 1- NEFROLOJİ', 'ENFEKSİYON HAST. D -2 UYGULAMA'
        m = re.search(r"GRUBU.*?(?<![A-ZÇĞİÖŞÜ])([A-H])\s*-?\s*([1-9])(?!\d)()", T)
    if m:
        L, n1, n2 = m.groups()
        n2 = n2 or None
        if L not in letters:
            return ["-"]
        if not n1:
            return [L] if L in roster_tags else ["-"]
        if donem == 4:
            tag = f"{L}{n1}-{n2}" if n2 else f"{L}{n1}"
            # Amfi programında alt grup açıkça yazılıysa, aynı gün ders tablosunda o alt gruba ait
            # ayrı bir satır bulunmasını şart koşma. Öğrenci listesinde bu etiketin bulunması yeterli.
            return [tag] if tag in roster_tags else ["-"]
        # Dönem 5'te aynı ana grubun farklı rotasyonlarında 2'li/3'lü alt grup yapısı değişebilir.
        # Önce amfi başlığıyla aynı branşı eşleştir; çakışan/eksik bilgi varsa salonu tahmin etme.
        sizes = subgroup_size(week_events, L, T)
        if len(sizes) != 1:
            return ["-"]
        tag = next(iter(sizes)) + L + n1
        return [tag] if tag in roster_tags else ["-"]
    words, tags, ad = _W(a["t"]), set(), depts(a["t"])
    rotation = next((dl for pattern, dl in ROTATION_HINTS if re.search(pattern, T)), None)
    for e in day_events:
        if not (a["s"] and e["s"] and e["e"] and _M(a["s"]) < _M(e["e"]) and _M(e["s"]) < _M(a["e"] or a["s"]) + 1):
            continue
        # Eşleştirme sırası: açık bölüm adı/kısaltması, açık rotasyon eşlemesi veya ayırt edici tam sözcük.
        # Kısa kök parçaları kullanılmaz; ör. benzer başlayan farklı branş adları eşleşmesin.
        if (words & _W(e["t"])) or (ad and ad & depts(e["t"])) or (rotation and e.get("dl") == rotation):
            tags |= set(e["g"])
    # Yalnız resmî öğrenci listesinde bulunan grup etiketleri yayımlanır.
    tags &= roster_tags
    return sorted(tags) or ["-"]


def build_common(donem, src, students):
    warn, ev = [], []
    for name, grid in src["ders"].items():
        m = re.search(r"([A-G])\s*(GRUBU)?\s*$", up(name)) if donem == 4 else re.search(rf"^{donem}\s*([A-G])$", up(name).replace(" ", ""))
        if not m or (donem == 4 and "GRUBU" not in up(name)):
            continue
        ev += weekly(grid, m.group(1), donem, warn, name)
    week, am = amfi_rows(src["amfi"], donem, warn=warn)
    # Resmî öğrenci listesi alt grup etiketlerinin doğrulama kaynağıdır.
    st = students(src["ogrenci"])
    roster_tags = {tag for tags in st.values() for tag in tags}
    letters = {tag for tag in roster_tags if len(tag) == 1}
    by_day, by_week = {}, {}
    for e in ev:
        if e.get("k") == "lunch":
            continue
        by_day.setdefault(e["d"], []).append(e)
        day = dt.date.fromisoformat(e["d"])
        monday = (day - dt.timedelta(days=day.weekday())).isoformat()
        by_week.setdefault(monday, []).append(e)
    for a in am:  # bu dönemlerde amfi satırı bir grubun ya da alt grubun ders salonudur
        day = dt.date.fromisoformat(a["d"])
        monday = (day - dt.timedelta(days=day.weekday())).isoformat()
        a["lg"], a["g"] = amfi_tags(
            a, by_day.get(a["d"], []), by_week.get(monday, []), letters, donem, roster_tags
        ), None
    for e in ev:  # boş alanlar yayımlanan dosyayı gereksiz büyütüyor
        for k in ("h", "ad", "y", "dl"):
            if not e.get(k):
                e.pop(k, None)
    # kaynakta aynı satır bazen iki kez yazılmış (ör. bütünleme haftası, bayram): birebir aynıları bir kez tutulur
    seen, uniq = set(), []
    for e in ev:
        k = json.dumps(e, sort_keys=True, ensure_ascii=False)
        if k not in seen:
            seen.add(k)
            uniq.append(e)
    ev = uniq
    data = {"v": 1, "donem": donem, "amfiWeek": week, "events": ev, "uyg": [], "amfi": am}
    groups = sorted({g for e in ev for g in e["g"] if len(g) == 1})
    stats = {"students": len(st), "events": len(ev), "groups": len(groups), "amfi": len(am)}
    return data, st, stats, warn
