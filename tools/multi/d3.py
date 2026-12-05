"""Dönem 3 Türkçe: A/B grupları ayrı ders programı; hasta başı (İç H. / ÇSvH), öğretim üyesi uygulaması (alt grup A1–B8),
mikrobiyoloji-patoloji uygulaması (ayrı liste: A1, A2, B1, B2).

Kaynaklar ve kurallar
- Öğretim üyesi uygulama tabloları (A ve B grubu ayrı Excel): her dilim için tarih × anabilim dalı tablosu (hücrede alt grup:
  "A3", birden çok alt grup: "A1-A2-A7", ayrı saatli: "B2 8.30-9.10") ve tablonun altında anabilim dallarının konuları
  (bazı başlıklarda yer de yazar: "Romatoloji (İç Hastalıkları AD-B Blok 2.Kat - Romatoloji Dersanesi)").
  Saat: o günün ders programındaki "Öğretim üyesi Uygulama N" satırından (ör. 5 Mayıs 11:50-12:30); yoksa tablo başlığından.
- Ders programında yalnız bazı alt gruplara yazılmış ek oturumlar ("Öğretim üyesi Uygulama A1 / A3 / A5", "… B4 GRUBU -
  KAN MERKEZİ"): yalnız o alt gruplara; anabilim dalı başlıkta, tabloda (aynı saatli hücre) ya da haftalık amfi programında
  yazıyorsa o, yazmıyorsa tahmin edilmez.
- Hasta başı: Pazartesi-Perşembe A grubu İç Hastalıkları (Dahiliye), B grubu Çocuk Sağlığı (Pediatri); Salı-Cuma tersi.
  Gün gün hangi grubun hangi bölüme gittiği A grubu ders programındaki "A Grubu (İç H.) B Grubu (ÇSvH)" yazısından okunur
  (B grubu programında bu etiketler çoğu gün ters yazılmış; İç Hastalıkları metni ve A programı yukarıdaki kuralı doğrular).
  O gün A programında satır yoksa kural uygulanır. Uygulama numarası başlıktan ("Hasta Başı Uygulama-12"), konusu iki
  belgedeki konu listelerinden.
- Mikrobiyoloji-patoloji: uygulama programındaki tarih, alt grup ve dilim kodu ("KL 1": Kan-Lenfoid 1. uygulama); saat
  hücrede yazıyorsa o, yoksa o grubun ders programındaki "Uygulama (Patoloji / Mikrobiyoloji)" satırı; konu, öğretim üyesi
  tablolarının altındaki Mikrobiyoloji / Patoloji konularından (uygulama 1 / 2 ayrı).
"""
import datetime as dt
import re
from .common import cell, clean, low, up, tr_title, parse_date, time_range, norm_no, ders_rows, amfi_rows

DEPT = {"İÇH": "İç Hastalıkları", "ÇSVH": "Çocuk Sağlığı ve Hastalıkları", "ÇSH": "Çocuk Sağlığı ve Hastalıkları"}
DILIM_KOD = {"H": "HAREKET", "KL": "KAN", "D": "DOLAŞIM", "SL": "SOLUNUM", "END": "ENDOKRİN", "ÜRG": "ÜROGENİTAL"}
# dilim anahtarı -> gösterilen ad
DILIM_AD = {"HAREKET": "Hareket II", "KAN": "Kan-Lenfoid II", "DOLAŞIM": "Dolaşım II", "SOLUNUM": "Solunum II",
            "ENDOKRİN": "Endokrin-Metabolizma II", "SİNDİRİM": "Sindirim II", "ÜROGENİTAL": "Ürogenital ve Üreme II",
            "SİNİR": "Sinir Duyu II"}

NAMEFIX = {"Kbb": "KBB", "Geratri": "Geriatri", "Gastroent.": "Gastroenteroloji", "Çocuk Gastro.": "Çocuk Gastroenterolojisi",
           "Göğüs Hast.": "Göğüs Hastalıkları", "Genel Cer.": "Genel Cerrahi", "İç Hast.": "İç Hastalıkları",
           "Çocuk Kardiyo": "Çocuk Kardiyolojisi", "Çocuk Kardiyoloji": "Çocuk Kardiyolojisi", "Çocuk Nefroloji": "Çocuk Nefrolojisi",
           "Çocuk End.- Met.": "Çocuk Endokrin ve Metabolizma", "İç Hast. Endokrin": "Endokrinoloji", "İç Hast. Tıbbi Genetik": "Tıbbi Genetik",
           "Çocuk Nöroloji": "Çocuk Nörolojisi", "Çocuk Hematolojisi": "Çocuk Hematolojisi", "Göz": "Göz Hastalıkları",
           "Biyokimya": "Klinik Biyokimya"}

# Anabilim dalı adını (tablo sütunu, konu başlığı, amfi satırı, ders programı başlığı) ortak bir anahtara çevirir.
# Sıra önemlidir: özel olan önce ("ÇOCUK HEMATOLOJİSİ" "HEMATOLOJİ"den, "ÇOCUK SAĞLIĞI (ALLERJİ)" "ALLERJİ"den önce).
_CS = r"(?:ÇOCUK|SAĞLIĞI\s*\()"
DEPT_RULES = [
    ("Ç-ENDMET", r"ÇOCUK\s*END\W*\s*MET"),
    ("Ç-ROMATOLOJİ", _CS + r".*ROMATOLOJ"), ("Ç-HEMATOLOJİ", _CS + r".*HEMATOLOJ"), ("Ç-KARDİYOLOJİ", _CS + r".*KARDİYO"),
    ("Ç-GENEL PEDİATRİ", r"GENEL\s*PEDİATRİ"), ("Ç-ALLERJİ", _CS + r".*AL+ERJ"), ("Ç-ENDOKRİN", _CS + r".*ENDOKR"),
    ("Ç-METABOLİZMA", _CS + r".*METABOL"), ("Ç-GASTRO", _CS + r".*GASTRO"), ("Ç-NEFROLOJİ", _CS + r".*NEFROLOJ"),
    ("Ç-NÖROLOJİ", _CS + r".*NÖROLOJ"), ("Ç", r"^(ÇOCUK\s*)?SAĞLIĞI|ÇOCUK\s*SAĞLIĞI"),
    ("İ-ALLERJİ", r"AL+ERJ"), ("İ-DAHİLİYE", r"(ACİL|GENEL)\s*DAHİLİYE"), ("İ-GERİATRİ", r"GERİ?ATR"),
    ("İ-GENETİK", r"GENETİK"), ("İ-ENDOKRİN", r"ENDOKRİN"), ("İ-GASTRO", r"GASTRO"), ("İ-NEFROLOJİ", r"NEFROLOJ"),
    ("İ-HEMATOLOJİ", r"HEMATOLOJ"), ("KAN MERKEZİ", r"KAN\s*MERKEZ"), ("KDC", r"KALP\s*DAMAR"),
    ("KARDİYOLOJİ", r"KARDİYOLOJ"), ("GÖĞÜS CER", r"GÖĞÜS\s*CERRAH"), ("GÖĞÜS HAST", r"GÖĞÜS\s*HAST"),
    ("ANESTEZİ", r"ANESTEZ"), ("KBB", r"\bKBB\b|KULAK\s*BURUN"), ("NÜKLEER", r"NÜKLEER"), ("BİYOKİMYA", r"BİYOKİMYA"),
    ("GENEL CER", r"GENEL\s*CER"), ("KADIN DOĞUM", r"KADIN\s*DOĞUM"), ("ÜROLOJİ", r"ÜROLOJ"), ("DERMATOLOJİ", r"DERMATOLOJ"),
    ("NÖROLOJİ", r"NÖROLOJ"), ("GÖZ", r"\bGÖZ\b"), ("FTR", r"FİZİK\s*TEDAVİ"), ("ORTOPEDİ", r"ORTOPEDİ"),
    ("ROMATOLOJİ", r"ROMATOLOJ"), ("SPOR", r"SPOR\s*HEK"), ("FARMAKOLOJİ", r"^FARMAKOLOJİ"),
    ("MİKROBİYOLOJİ", r"^MİKROBİYOLOJİ"), ("PATOLOJİ", r"^PATOLOJİ"), ("İ", r"^İÇ\s*HAST"),
]
KEY_AD = {"Ç-ENDMET": "Çocuk Endokrin ve Metabolizma", "Ç-ROMATOLOJİ": "Çocuk Sağlığı (Romatoloji)",
          "Ç-HEMATOLOJİ": "Çocuk Hematolojisi", "Ç-KARDİYOLOJİ": "Çocuk Kardiyolojisi", "Ç-GENEL PEDİATRİ": "Çocuk Genel Pediatri",
          "Ç-ALLERJİ": "Çocuk Sağlığı (Allerji)", "Ç-GASTRO": "Çocuk Gastroenterolojisi", "Ç-NEFROLOJİ": "Çocuk Nefrolojisi",
          "Ç-NÖROLOJİ": "Çocuk Nörolojisi", "Ç": "Çocuk Sağlığı", "İ-ALLERJİ": "Alerji", "İ-DAHİLİYE": "Acil Dahiliye",
          "İ-GERİATRİ": "Geriatri", "İ-GENETİK": "Tıbbi Genetik", "İ-ENDOKRİN": "Endokrinoloji", "İ-GASTRO": "Gastroenteroloji",
          "İ-NEFROLOJİ": "Nefroloji", "İ-HEMATOLOJİ": "Hematoloji", "KAN MERKEZİ": "Kan Merkezi", "KDC": "Kalp Damar Cerrahisi",
          "KARDİYOLOJİ": "Kardiyoloji", "GÖĞÜS CER": "Göğüs Cerrahisi", "GÖĞÜS HAST": "Göğüs Hastalıkları",
          "ANESTEZİ": "Anesteziyoloji", "KBB": "KBB", "NÜKLEER": "Nükleer Tıp", "BİYOKİMYA": "Klinik Biyokimya",
          "GENEL CER": "Genel Cerrahi", "KADIN DOĞUM": "Kadın Doğum", "ÜROLOJİ": "Üroloji", "DERMATOLOJİ": "Dermatoloji",
          "NÖROLOJİ": "Nöroloji", "GÖZ": "Göz Hastalıkları", "FTR": "Fizik Tedavi", "ORTOPEDİ": "Ortopedi",
          "ROMATOLOJİ": "Romatoloji", "SPOR": "Spor Hekimliği", "İ": "İç Hastalıkları"}
# konu listesinde bir satırın anabilim dalı başlığı olup olmadığı (içerik satırları bu kalıplara uymaz:
# "Nörolojik muayene 1", "Farmakolojide tarama testleri", "İç hastalıklarında ilaç araştırmaları" …)
_HDR = re.compile(r"^(ÇOCUK\s+SAĞLIĞI|SAĞLIĞI\s*\(|FARMAKOLOJİ\s*$|FİZİK\s+TEDAVİ\s*$|MİKROBİYOLOJİ\b|ORTOPEDİ\s*$|PATOLOJİ\b|"
                  r"ROMATOLOJİ\b|SPOR\s+HEKİMLİĞİ\s*$|İÇ\s+HASTALIKLARI\b|KAN\s+MERKEZİ\s*$|KALP\s+DAMAR\s+CERRAHİSİ\s*$|"
                  r"KARDİYOLOJİ\s*$|GÖĞÜS\s+CERRAHİSİ\s*$|GÖĞÜS\s+HASTALIKLARI\s*$|KULAK\s+BURUN\s+BOĞAZ\s*$|ANESTEZİYOLOJİ\b|"
                  r"KLİNİK\s+BİYOKİMYA\s*$|NÜKLEER\s+TIP\b|GENEL\s+CERRAHİ\s*$|KADIN\s+DOĞUM\s*$|ÜROLOJİ\s*$|DERMATOLOJİ\s*$|"
                  r"GÖZ\s+HASTALIKLARI\s*$|NÖROLOJİ\s*$)")
_YER = re.compile(r"BLOK|KAT\b|BODRUM|ODASI|DERSANE|ÜNİTE|BİNASI|SALON|DERSLİ", re.I)
_SUB = re.compile(r"(?<![A-ZÇĞİÖŞÜ0-9])([AB])\s*([1-8])(?![0-9])")


def dept_key(s):
    t = re.sub(r"\s+", " ", up(clean(s)))
    for k, rx in DEPT_RULES:
        if re.search(rx, t):
            return k
    return ""


def _uyumlu(a, b):
    """İki anahtar aynı bölümü mü gösteriyor ("Ç" = herhangi bir çocuk sağlığı bilim dalı, "Ç-ENDMET" = endokrin + metabolizma)."""
    if not a or not b:
        return False
    if a == b:
        return True
    fam = lambda k: {"Ç-ENDOKRİN", "Ç-METABOLİZMA"} if k == "Ç-ENDMET" else {k}  # noqa: E731
    if fam(a) & fam(b):
        return True
    return (a == "Ç" and b.startswith("Ç-")) or (b == "Ç" and a.startswith("Ç-"))


def dilim_key(s):
    t = up(clean(s))
    for k in ("HAREKET", "KAN", "DOLAŞIM", "SOLUNUM", "ENDOKRİN", "SİNDİRİM", "ÜROGENİTAL", "SİNİR"):
        if k in t:
            return k
    return ""


def amfi_groups(am):
    """3A/3B ders amfileri ('TÜRKÇE-A') ve öğretim üyesi uygulaması salonları ('A3 - A-4 - KARDİYOLOJİ')."""
    for a in am:
        t = up(a["t"])
        m = re.search(r"TÜRKÇE\s*-?\s*([AB])\b", t) or re.search(r"\b([AB])\s*GRUBU", t)
        if m:
            a["lg"] = [m.group(1)]
        tail = t.split("DİLİMİ", 1)[-1]
        subs = sorted({f"{x}{y}" for x, y in re.findall(r"\b([AB])\s*-?\s*([1-8])\b", tail)})
        if subs:
            a["sub"] = subs
        a["g"] = None
    return am


def students(main, mp_grid):
    mp = {}
    for r in mp_grid:
        no, g = norm_no(r[0] if r else None), up(cell(r, 3))
        if no and re.fullmatch(r"[AB][12]", g):
            mp[no] = g
    out = {}
    for r in main:
        no = norm_no(cell(r, 0))
        g = up(cell(r, 3))[:1]
        if not no or g not in ("A", "B"):
            continue
        sub = up(cell(r, 4))
        tags = [g] + ([sub] if re.fullmatch(r"[AB][1-8]", sub) else [])
        if no in mp:
            tags.append("mp:" + mp[no])
        out[no] = tags
    return out, len(mp)


# ---------------------------------------------------------------- hasta başı
def _hb_topics(paras):
    """'İçH - U 1' / 'ÇSH -U 1' başlığından sonra gelen konu metni (tam metin)."""
    topics, key = {}, None
    for p in paras:
        m = re.match(r"^(\S+)\s*-\s*U\s*(\d+)$", clean(p))
        if m and re.search(r"(?i)h$", m.group(1)):
            key = ("ÇSVH" if "S" in up(m.group(1)) else "İÇH", int(m.group(2)))
            continue
        if key and key not in topics and len(clean(p)) > 15:
            topics[key] = clean(p)
        key = None if key in topics else key
    return topics


def hasta_basi(doc, group):
    """tarih -> (bölüm kodu, U no) — belgedeki tablo; ve konular."""
    paras, tables = doc
    out = {}
    for t in tables:
        for r in t:
            for j in range(0, len(r) - 1):
                d = parse_date(r[j]) if re.search(r"\d{1,2}\.\d{1,2}\.\d{4}", r[j] or "") else None
                m = re.search(r"([İI]çH|ÇSv?H)\s*U\s*(\d+)", r[j + 1] or "", re.I)
                if d and m:
                    k = "İÇH" if low(m.group(1)).startswith(("iç", "ıç")) else "ÇSVH"
                    out[d.isoformat()] = (k, int(m.group(2)))
    return out, _hb_topics(paras)


def hb_label(title, g):
    """'Hasta Başı Uygulama-1 A Grubu (İç H.) B Grubu (ÇSvH)' -> g grubunun bölümü ('İÇH' / 'ÇSVH' / '')."""
    m = re.search(rf"\b{g}\s*GRUBU\s*\(([^)]*)\)", up(title))
    if not m:
        return ""
    return "İÇH" if "İÇ" in m.group(1) else ("ÇSVH" if re.search(r"Ç\s*S", m.group(1)) else "")


# Pazartesi-Perşembe: A Dahiliye, B Pediatri; Salı-Cuma: A Pediatri, B Dahiliye
HB_KURAL = {0: {"A": "İÇH", "B": "ÇSVH"}, 3: {"A": "İÇH", "B": "ÇSVH"}, 1: {"A": "ÇSVH", "B": "İÇH"}, 4: {"A": "ÇSVH", "B": "İÇH"}}


# ---------------------------------------------------------------- öğretim üyesi uygulaması
def _hucre(v):
    """Tablo hücresi -> ([alt gruplar], (başlangıç, bitiş) ya da None)."""
    t = up(clean(v))
    if not t or re.fullmatch(r"[-–—\s]*", t):
        return [], None
    subs = [f"{a}{b}" for a, b in _SUB.findall(t)]
    s, e = time_range(t)
    return list(dict.fromkeys(subs)), ((s, e) if s and e else None)


def _konu_bloklari(lines):
    """Tablonun altındaki konu satırları -> {anahtar: {"ad": başlık, "yer": yer, "p": {0: [...], 1: [...], 2: [...]}}}.
    "Uygulama 1." / "Uygulama 2." satırları bir bölümün uygulamalarını ayırır (0: ortak)."""
    out, cur = {}, None
    for raw in lines:
        line = clean(raw)
        if not line:
            continue
        U = up(line)
        if _HDR.match(U):
            on = re.match(r"^(PATOLOJİ|MİKROBİYOLOJİ|FARMAKOLOJİ)\b", U)
            k = on.group(1) if on else dept_key(line)
            ad, yer, rest = line, "", ""
            m = re.match(r"^(.*?)\s*\((.*)\)\s*$", line)
            if m and _YER.search(m.group(2)):
                ad, yer = m.group(1), m.group(2)
            elif on and not m:   # "Patoloji Kardiyovasküler Sistem", "Mikrobiyoloji Uygulama 1.": başlıktan sonrası içerik
                head = re.match(r"^(\S+)\s*(.*)$", line)
                ad, rest = head.group(1), head.group(2)
            if up(ad).startswith("SAĞLIĞI"):
                ad = "Çocuk " + ad
            cur = out.setdefault(k, {"ad": clean(ad), "yer": clean(yer), "p": {0: []}, "_n": 0})
            if rest:
                line, U = rest, up(rest)
            else:
                continue
        if cur is None:
            continue
        m = re.match(r"^UYGULAMA\s*(\d)\s*\.?\s*(.*)$", U)
        if m:
            cur["_n"] = int(m.group(1))
            cur["p"].setdefault(cur["_n"], [])
            line = clean(line[len(line) - len(m.group(2)):]) if m.group(2) else ""
            if not line:
                continue
        part = cur["p"].setdefault(cur["_n"], [])
        if line not in part and line not in cur["p"][0]:   # kaynakta aynı satır iki kez yazılmış olabilir
            part.append(line)
    for b in out.values():
        b.pop("_n", None)
        b["p"] = {k: v for k, v in b["p"].items() if v}
    return out


def ogretim_tablolari(sheets, G, warn):
    """Bir grubun öğretim üyesi uygulama tablosu -> dilimler:
    [{"key", "ad", "s", "e", "cols": [sütun adı], "rows": [(tarih, {sütun: hücre})], "konu": {...}}]"""
    dilimler = []
    for grid in sheets.values():
        cur, lines = None, []

        def kapat():
            if cur is not None:
                cur["konu"] = _konu_bloklari(lines)
                dilimler.append(cur)
        for r in grid:
            a = r[0] if r else None
            sa = clean(a)
            if "UYGULAMA PROGRAMI" in up(sa):
                kapat()
                s, e = time_range(sa)
                cur, lines = {"key": dilim_key(sa), "ad": sa, "s": s or "11:10", "e": e or "12:10", "cols": [], "rows": []}, []
                continue
            if cur is None:
                continue
            if low(sa).startswith("anabilim"):
                cur["cols"] = [clean(x).replace("\n", " ") if x else "" for x in r]
                continue
            if isinstance(a, (dt.datetime, dt.date)) and cur["cols"]:
                d = parse_date(a)
                cur["rows"].append((d.isoformat(), {j: r[j] for j in range(1, min(len(r), len(cur["cols"]))) if r[j] not in (None, "")}))
                continue
            if sa and up(sa) != "TARİH":
                lines.append(sa)
        kapat()
    for dl in dilimler:
        _rotasyon_duzelt(dl, G, warn)
    return dilimler


def _rotasyon_duzelt(dl, G, warn):
    """Her alt grubun her sütuna dilim boyunca bir kez gittiği tablolarda tek hücrelik yazım hatası: bir satırda bir alt grup
    iki kez yazılmış, biri hiç yok ve iki hücreden yalnız biri o alt grubun daha önce gittiği sütundaysa (ör. Sindirim
    24 Mart: B sütununda A4 iki kez, A8 hiç yok), o hücre eksik alt gruba verilir ve uyarı yazılır."""
    tum = {f"{G}{i}" for i in range(1, 9)}
    tek = lambda v: (lambda s: s[0] if len(s[0]) == 1 and not s[1] else None)(_hucre(v))  # noqa: E731
    for i, (d, row) in enumerate(dl["rows"]):
        cells = {j: tek(v) for j, v in row.items()}
        if len(cells) != 8 or any(v is None for v in cells.values()):
            continue
        vals = [v[0] for v in cells.values()]
        dup = [x for x in set(vals) if vals.count(x) == 2]
        miss = tum - set(vals)
        if len(dup) != 1 or len(miss) != 1 or len(set(vals)) != 7:
            continue
        X, Y = dup[0], next(iter(miss))
        diger = [r for k, (_, r) in enumerate(dl["rows"]) if k != i]
        sutunda = lambda j, s: any(tek(r.get(j)) == [s] for r in diger)  # noqa: E731
        # sütunlar diğer satırlarda tekrar etmemeli (her alt grup her sütuna bir kez)
        if any(len([tek(r.get(j)) for r in diger if tek(r.get(j))]) != len({tuple(tek(r.get(j))) for r in diger if tek(r.get(j))})
               for j in cells):
            continue
        aday = [j for j, v in cells.items() if v == [X] and sutunda(j, X) and not sutunda(j, Y)]
        if len(aday) == 1:
            j = aday[0]
            row[j] = Y
            warn.append(f"öğretim üyesi {G} {dl['key']} {d}: '{dl['cols'][j]}' sütununda {X} iki kez yazılmış, {Y} hiç yok; "
                        f"{X} bu sütuna daha önce gitmiş, {Y} gitmemiş: {Y} olarak okundu")


def _ad(col):
    n = tr_title(col)
    return NAMEFIX.get(n, n)


def _konu_metni(blok, n=None):
    """Konu bloğu -> metin (satırlar '\n' ile). n verilirse yalnız o uygulamanın konusu (+ ortak satırlar)."""
    if not blok:
        return ""
    p = blok["p"]
    if n and n in p:
        lines = p.get(0, []) + p[n]
    else:
        lines = []
        for k in sorted(p):
            if k:
                lines.append(f"Uygulama {k}:")
            lines += p[k]
    return "\n".join(lines)


def _blok_bul(konu, key):
    """Sütun/başlık anahtarına uyan konu blokları (birden çok olabilir: Çocuk End.-Met. = Endokrin + Metabolizma)."""
    if not key:
        return []
    if key in konu:
        return [konu[key]]
    fam = [b for k, b in konu.items() if _uyumlu(key, k) and k != "Ç"]
    if key == "Ç-ENDMET":
        return fam
    return fam if len(fam) == 1 else []


def _birlesik(bloklar):
    if not bloklar:
        return None
    if len(bloklar) == 1:
        return bloklar[0]
    p = {0: []}
    for b in bloklar:
        p[0] += [f"{b['ad']}:"] + [x for k in sorted(b["p"]) for x in b["p"][k]]
    return {"ad": " · ".join(b["ad"] for b in bloklar), "yer": next((b["yer"] for b in bloklar if b["yer"]), ""), "p": p}


# ---------------------------------------------------------------- mikrobiyoloji-patoloji
def mikpat(doc):
    """Mikrobiyoloji / Patoloji uygulama programı -> kayıtlar (mp:A1 …); konu için dilim kodu ve uygulama no."""
    _, tables = doc
    out = []
    for t in tables:
        for r in t:
            if len(r) < 6:
                continue
            raw = r[3] or ""
            d = parse_date(raw) if re.search(r"\d{1,2}\.\d{1,2}\.\d{4}", raw) else None
            if not d:
                continue
            s, e = time_range(raw)
            for j, name in ((4, "Mikrobiyoloji"), (5, "Patoloji")):
                v = clean(r[j])
                m = re.match(r"([AB][12])\s*-", up(v))
                if not m:
                    continue
                code = re.search(r"\(\s*([A-ZÇĞİÖŞÜ]+)\s*(\d?)\s*\)", up(v))
                out.append({"d": d.isoformat(), "s": s, "e": e, "n": name, "hoca": "", "g": ["mp:" + m.group(1)], "y": "",
                            "_kod": code.group(1) if code else "", "_no": int(code.group(2)) if code and code.group(2) else None,
                            "_saat": bool(s and e)})
    return out


# ---------------------------------------------------------------- derleme
def _tm(x):
    return int(x[:2]) * 60 + int(x[3:]) if x else None


def _ortusur(a1, a2, b1, b2):
    return None not in (a1, a2, b1, b2) and _tm(a1) < _tm(b2) and _tm(b1) < _tm(a2)


def build(src):
    st, n_mp = students(src["ogrenci"], next(iter(src["mikpat_liste"].values())))
    ders = {"A": ders_rows(src["ders_A"], "A"), "B": ders_rows(src["ders_B"], "B")}
    ev = ders["A"] + ders["B"]
    warn, kn = [], {}   # kn: konu metinleri (aynı metin bir kez saklanır; kayıtların "kon" alanı anahtarı gösterir)

    def konu_ekle(metin):
        if not metin:
            return ""
        k = next((k for k, v in kn.items() if v == metin), None)
        if not k:
            k = f"k{len(kn) + 1}"
            kn[k] = metin
        return k

    # ---- hasta başı
    hb = {"A": hasta_basi(src["hastabasi_A"], "A"), "B": hasta_basi(src["hastabasi_B"], "B")}
    konular = {}
    for G in ("B", "A"):   # A belgesindeki konular öncelikli; eksikler B belgesinden
        konular.update(hb[G][1])
    lab_a = {}
    for x in ders["A"]:
        if up(x["t"]).startswith("HASTA BAŞI"):
            lab_a[x["d"]] = {"A": hb_label(x["t"], "A"), "B": hb_label(x["t"], "B")}
    istisna, ters_b = [], 0
    for x in ev:
        g = x["g"][0]
        T = up(x["t"])
        if T.startswith("HASTA BAŞI"):
            wd = dt.date.fromisoformat(x["d"]).weekday()
            kural = HB_KURAL.get(wd, {}).get(g, "")
            k = (lab_a.get(x["d"]) or {}).get(g) or kural or hb_label(x["t"], g)
            if kural and k != kural:
                istisna.append(f"{x['d']} {g}")
            if g == "B" and hb_label(x["t"], "B") and hb_label(x["t"], "B") != k:
                ters_b += 1
            mn = re.search(r"UYGULAMA\s*-?\s*(\d+)", T)
            no = int(mn.group(1)) if mn else None
            if no is None and g == "A" and hb["A"][0].get(x["d"], ("",))[0] == k:
                no = hb["A"][0][x["d"]][1]
            if g == "A" and x["d"] in hb["A"][0] and hb["A"][0][x["d"]] != (k, no):
                warn.append(f"hasta başı A {x['d']}: ders programı {k} U{no}, tablo {hb['A'][0][x['d']][0]} U{hb['A'][0][x['d']][1]}")
            x["t"] = f"Hasta Başı Uygulaması · {DEPT.get(k, 'İç H. / ÇSvH')}"
            x["h"], x["ad"], x["y"] = "", "", ""
            if no:
                metin = konular.get((k, no), "")
                x["kon"] = konu_ekle(f"{'İçH' if k == 'İÇH' else 'ÇSvH'} U{no}" + (f": {metin}" if metin else ""))
        elif T.startswith("ÖĞRETİM ÜYESİ UYGULAMA") or T.startswith("UYGULAMA (PATOLOJİ"):
            x["t"] = "UYGULAMA · " + ("Öğretim üyesi uygulaması" if T.startswith("ÖĞRETİM") else "Patoloji / Mikrobiyoloji")
    if istisna:
        warn.append("hasta başı: A programında genel kuraldan (Pzt-Per A Dahiliye, Sal-Cum A Pediatri) farklı günler, "
                    "A programına göre okundu: " + ", ".join(istisna))
    if ters_b:
        warn.append(f"hasta başı: B programındaki {ters_b} günün grup etiketi A programının ve genel kuralın tersi; "
                    "A programına göre okundu")

    # ---- öğretim üyesi uygulaması
    week, am = amfi_rows(src["amfi"], 3, group_re=r"(?!)", warn=warn)
    am = amfi_groups(am)
    uy = []
    tablolar = {G: ogretim_tablolari(src[f"ogruye_{G}"], G, warn) for G in ("A", "B")}
    for G, dilimler in tablolar.items():
        ou_rows = _ders_ou_hepsi(src[f"ders_{G}"])
        for dl in dilimler:
            for d, row in dl["rows"]:
                ana = [x for x in ou_rows if x[0] == d and not _SUB.search(up(x[3]))]
                s, e = (ana[0][1], ana[0][2]) if len(ana) == 1 else (dl["s"], dl["e"])
                if len(ana) != 1 and any(not _hucre(v)[1] for v in row.values()):
                    warn.append(f"öğretim üyesi {G} {d}: ders programında bu gün için {len(ana)} ana uygulama satırı; tablo saati kullanıldı")
                for j, v in row.items():
                    col = dl["cols"][j] if j < len(dl["cols"]) else ""
                    if not col:
                        continue
                    subs, saat = _hucre(v)
                    key = dept_key(col)
                    bloklar = _blok_bul(dl["konu"], key)
                    blok = _birlesik(bloklar)
                    n = _ad(col)
                    if key == "Ç" and blok:   # tabloda yalnız "ÇOCUK SAĞLIĞI": bilim dalı konu başlığında yazar
                        n = blok["ad"]
                    if key and not bloklar and key not in ("FARMAKOLOJİ",):
                        warn.append(f"öğretim üyesi {G} {dl['key']}: '{col}' sütununun konusu bulunamadı")
                    for sub in subs:
                        if sub[0] != G:
                            continue
                        uy.append({"d": d, "s": saat[0] if saat else s, "e": saat[1] if saat else e, "n": n,
                                   "hoca": "Öğretim üyesi uygulaması", "g": [sub], "y": "", "dl": DILIM_AD.get(dl["key"], tr_title(dl["ad"])),
                                   "_key": key, "_yer": blok["yer"] if blok else "", "_k": _konu_metni(blok)})
        # ders programında yalnız bazı alt gruplara yazılmış ek oturumlar
        for x in ou_rows:
            d, s, e, title, dlad = x
            subs = [f"{a}{b}" for a, b in _SUB.findall(up(title)) if a == G]
            if not subs:
                continue
            kalan = re.sub(r"ÖĞRETİM ÜYESİ UYGULAMA\s*\d*|GRUBU|UYGULAMA|[AB]\s*[1-8](?![0-9])|[-/]", " ", up(title))
            key = dept_key(kalan)
            for sub in subs:
                var = next((u for u in uy if u["d"] == d and u["g"] == [sub] and u["s"] == s and u["e"] == e), None)
                if var:   # tablo da aynı oturumu saatiyle yazmış (ör. 'B2 8.30-9.10'): tablodaki kayıt kullanılır
                    var["not"] = f"Ek oturum (ders programında: {clean(title)})"
                    continue
                dl = _dilim_sec(tablolar[G], d, key, dilim_key(dlad))
                blok = _birlesik(_blok_bul(dl["konu"], key)) if dl and key else None
                uy.append({"d": d, "s": s, "e": e, "n": KEY_AD.get(key, _ad(kalan)) if key else "Öğretim üyesi uygulaması",
                           "hoca": "Öğretim üyesi uygulaması" if key else "", "g": [sub], "y": "",
                           "dl": DILIM_AD.get(dl["key"]) if dl else "", "_key": key, "_yer": blok["yer"] if blok else "",
                           "_k": _konu_metni(blok), "_ek": True,
                           "not": f"Ek oturum: ders programında yalnız {', '.join(subs)} için yazılı"})
    # aynı alt grup, aynı gün ve saat, aynı bölüm iki kez (birleşik hücre: 'A1-A2' iki sütuna yayılmış): bir kez
    tekil, gor = [], set()
    for u in uy:
        k = (u["d"], u["s"], u["e"], u["g"][0], u["_key"] or u["n"])
        if k in gor:
            continue
        gor.add(k)
        tekil.append(u)
    uy = tekil

    # ---- haftalık amfi programı: salon; ek oturumun bölümü; yalnız amfi programında yazan alt grup oturumları
    for a in am:
        if not a.get("sub"):
            continue
        a_s, a_e = time_range(re.sub(r"^.*?DİLİMİ", "", up(a["t"]))) if re.search(r"\d{1,2}[.:]\d{2}\s*-\s*\d{1,2}[.:]\d{2}", a["t"]) else (None, None)
        a_s, a_e = a_s or a["s"], a_e or a["e"]
        tail = re.sub(r"\d{1,2}[.:]\d{2}", " ", up(a["t"]).split("DİLİMİ", 1)[-1])
        tail = re.sub(r"[AB]\s*-?\s*[1-8](?![0-9])|TÜRKÇE|DÖNEM\s*-?\s*3|[AB]\s*GRUBU|UYGULAMA|[-.]", " ", tail)
        akey = dept_key(tail)
        if akey in ("PATOLOJİ", "MİKROBİYOLOJİ", "FARMAKOLOJİ"):
            continue
        for sub in a["sub"]:
            # (bu noktada uy yalnız öğretim üyesi uygulamalarıdır; mikrobiyoloji-patoloji aşağıda eklenir)
            hits = [u for u in uy if u["d"] == a["d"] and u["g"] == [sub] and _ortusur(u["s"], u["e"], a_s, a_e)]
            if not hits:
                if akey:
                    dl = _dilim_sec(tablolar[sub[0]], a["d"], akey, dilim_key(a["t"]))
                    blok = _birlesik(_blok_bul(dl["konu"], akey)) if dl else None
                    uy.append({"d": a["d"], "s": a_s, "e": a_e, "n": KEY_AD.get(akey, _ad(tail)), "hoca": "Öğretim üyesi uygulaması", "g": [sub],
                               "y": a["r"], "dl": DILIM_AD.get(dl["key"]) if dl else "", "_key": akey, "_yer": "",
                               "_k": _konu_metni(blok), "am": 1, "not": "Uygulama tablosunda ve ders programında yok; haftalık amfi programında yazılı"})
                continue
            u = next((u for u in hits if _uyumlu(u["_key"], akey)), None) or hits[0]
            if u["y"]:
                continue
            u["y"] = a["r"]
            if u.get("_ek") and not u["_key"] and akey:
                dl = _dilim_sec(tablolar[sub[0]], a["d"], akey, dilim_key(a["t"]))
                blok = _birlesik(_blok_bul(dl["konu"], akey)) if dl else None
                u.update({"n": KEY_AD.get(akey, _ad(tail)), "hoca": "Öğretim üyesi uygulaması", "_key": akey, "_k": _konu_metni(blok),
                          "dl": u["dl"] or (DILIM_AD.get(dl["key"]) if dl else "")})
            elif akey and u["_key"] and not _uyumlu(u["_key"], akey) and akey not in ("Ç", "İ"):
                u["not"] = f"Haftalık amfi programında bu saatte alt grubun için “{KEY_AD.get(akey, clean(_ad(tail)))}” yazıyor"

    # ---- mikrobiyoloji-patoloji
    pm_slot = {G: {} for G in ("A", "B")}
    for G in ("A", "B"):
        for x in ders[G]:
            if x["t"] == "UYGULAMA · Patoloji / Mikrobiyoloji":
                pm_slot[G].setdefault(x["d"], []).append((x["s"], x["e"]))
    for u in mikpat(src["mikpat_prog"]):
        G = u["g"][0][3]
        if not u["_saat"]:
            sl = pm_slot[G].get(u["d"], [])
            if len(sl) == 1:
                u["s"], u["e"] = sl[0]
            else:
                u["s"], u["e"] = "14:30", "16:20"
                if not sl:
                    u["not"] = "Ders programında bu gün için Patoloji / Mikrobiyoloji uygulama saati yok; asıl programdan teyit et"
        key = DILIM_KOD.get(u["_kod"], "")
        if u["_kod"] == "SND":   # Sindirim ya da Sinir Duyu: o grubun tablosunda tarihe en yakın olan
            key = _dilim_sec(tablolar[G], u["d"], "", "", aday=("SİNDİRİM", "SİNİR"))
            key = key["key"] if key else ("SİNDİRİM" if u["d"] < "2027-03-15" else "SİNİR")
        dl = next((x for x in tablolar[G] if x["key"] == key), None)
        blok = dl["konu"].get(dept_key(u["n"])) if dl else None
        u.update({"dl": DILIM_AD.get(key, ""), "_k": _konu_metni(blok, u["_no"]), "_key": dept_key(u["n"]), "ab": 1})
        uy.append(u)

    # konu ve yer: kayıtlara
    for u in uy:
        if u.get("_k"):
            u["kon"] = konu_ekle(u["_k"])
        if not u["y"] and u.get("_yer"):
            u["y"] = u["_yer"]
        for k in [k for k in u if k.startswith("_")]:
            del u[k]
    uy.sort(key=lambda u: (u["d"], u["s"] or "", u["g"][0], u["n"]))
    data = {"v": 1, "donem": 3, "amfiWeek": week, "events": ev, "uyg": uy, "amfi": am, "kn": kn}
    ou = [u for u in uy if u["hoca"] == "Öğretim üyesi uygulaması" or (not u["hoca"] and not u.get("ab"))]
    stats = {"students": len(st), "events": len(ev), "uyg": len(uy), "mikpat": n_mp, "amfi": len(am),
             "ogruye": len(ou), "hastabasi": sum(1 for x in ev if x["t"].startswith("Hasta Başı")),
             "ogruye_konulu": sum(1 for u in ou if u.get("kon")), "mikpat_konulu": sum(1 for u in uy if u.get("ab") and u.get("kon")),
             "hastabasi_konulu": sum(1 for x in ev if x["t"].startswith("Hasta Başı") and x.get("kon"))}
    need = {"students": 300, "events": 1500, "ogruye": 200, "mikpat": 300, "hastabasi": 50}
    return data, st, stats, need, warn


def _ders_ou_hepsi(rows):
    """Ders programındaki bütün 'Öğretim üyesi Uygulama' satırları: (tarih, başlama, bitiş, başlık, dilim)."""
    out = []
    for x in ders_rows(rows):
        if re.match(r"^ÖĞRETİM ÜYESİ UYGULAMA", up(x["t"])):
            out.append((x["d"], x["s"], x["e"], x["t"], x["dl"]))
    return out


def _dilim_sec(dilimler, d, key="", dkey="", aday=None):
    """Tarihe (ve varsa bölüme / dilim adına) göre bir grubun tablolarındaki dilim: tarih aralığının içinde olan, yoksa
    tarihe en yakın olan. key verilirse yalnız o bölümün sütunu olan dilimler; dkey verilirse yalnız o dilim."""
    c = []
    for dl in dilimler:
        if dkey and dl["key"] != dkey:
            continue
        if aday and dl["key"] not in aday:
            continue
        if key and not any(_uyumlu(dept_key(col), key) for col in dl["cols"][1:]):
            continue
        ds = [x[0] for x in dl["rows"]]
        if not ds:
            continue
        lo, hi = min(ds), max(ds)
        uz = 0 if lo <= d <= hi else min(abs((dt.date.fromisoformat(d) - dt.date.fromisoformat(z)).days) for z in (lo, hi))
        c.append((uz, dl))
    if not c and dkey:
        return _dilim_sec(dilimler, d, key, "", aday)
    return min(c, key=lambda x: x[0])[1] if c else None
