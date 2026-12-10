"""İngilizce Tıp Dönem 1–2 ortak okuyucuları: ders programındaki grup anmaları ('İ1', 'İ1 + İ2', 'İ1-1', 'i2', 'İ3'),
uygulama satırlarının uygulama tablosuyla birleştirilmesi, PDÖ grup listesi, amfi grup etiketleri.

Grup anmasının okunuşu, kaynaktaki yazım karışık olduğu için kümeler üzerinden yapılır: ders programındaki bir uygulama
satırı ile uygulama tablosundaki aynı gün, aynı saat, aynı dersin kaydı hangi öğrencilere düşüyorsa ona bakılır.
- iki kaynak aynı öğrencileri gösteriyorsa: tek kayıt (başlık programdan, yer ve eğitici tablodan), not yok;
- biri ötekinin içindeyse (ör. programda 'İ1-1', tabloda 'i1'): tablodaki grup esas alınır, öğrenciye "teyit et" notu;
- kümeler ayrıksa (ör. programda 1 Haziran İ2, tabloda 1 Haziran İ1): iki kayıt da gösterilir, ikisine de not.
Emin olunamayan her yorumda (yalnız programda olan alt grup yazımı, küçük harf, listede olmayan grup) not düşülür.
"""
import re

from .common import cell, clean, low, up, norm_no, time_range, parse_date, en_title

# grup anması: 'İ1', 'İ 2', 'İ1-1', 'i2', 'I2' (önünde harf/rakam yok, ardında rakam yok). 'I' ve 'i' yalnız rakama
# bitişikse sayılır: Roma rakamı ('CIRCULATION I') ya da kelime içi harf grup sanılmaz.
TOK = re.compile(r"(?<![A-Za-zÇĞİÖŞÜçğıöşü0-9])(İ ?|I|i)([1-9])(?:\s*-\s*([1-9]))?(?![0-9])")
HARF = "A-Za-zÇĞİÖŞÜçğıöşü"
# ders programındaki (İngilizce) uygulama adı -> uygulama tablosundaki (Türkçe) adın küçük harfli parçası; sıra önemli
# (başlık hem İngilizce hem Türkçe büyük harfle aranır: 'FİZYOLOJİ UYGULAMA', 'UYGULAMA-Telafi -Temel Yaşam Desteği')
DERSLER = [
    (r"PROBLEM[\s-]*BASED|\bPBL\b|\bPDÖ\b", "pdö"),
    (r"BIOCHEM|BİYOKİMYA", "biyokimya"),
    (r"BIOPHYS|BİYOFİZİK", "biyofizik"),
    (r"MEDICAL BIOLOGY|TIBBİ BİYOLOJİ", "tıbbi biyoloji"),
    (r"MICROBIO|MİKROBİYOLOJİ", "mikrobiyoloji"),
    (r"PHYSIOLOG|FİZYOLOJİ", "fizyoloji"),
    (r"HISTOLOG|HİSTOLOJİ", "histoloji"),
    (r"PATHOLOG|PATOLOJİ", "patoloji"),
    (r"ANATOM", "anatomi"),
    (r"BASIC LIFE|TEMEL YAŞAM", "temel yaşam"),
    (r"INJURED", "yaralı"),
    (r"FRACTURE|FIRST AID", "kırık"),
    (r"MICROSCOPE", "mikroskop"),
    (r"HERE\s*&\s*NOW", "şimdi"),
    (r"COMMUNICATION", "iletişim"),
    (r"NABIZ|PULSE", "nabız"),
    (r"\bLEARNING\b", "öğrenme"),
    (r"NUTRITION", "beslenme"),
    (r"SUTUR", "dikiş"),
    (r"INJECTION", "enjeksiyon"),
]
# uygulama satırı (numaralı ders başlığı değil): 'LABORATORY SKILLS …', 'DISSECTION (1/13)', 'Informed Consent İ3' …
UYG_KELIME = re.compile(r"LABORATORY SKILLS|DISSECTION|INFORMED CONSENT|COMMUNICATION SKILLS|HERE\s*&\s*NOW|\bPBL\b|PROBLEM[\s-]*BASED", re.I)


def ders_anahtari(t):
    """önce İngilizce okunuşla ('Telafi (Biyofizik) +(Microbiology 6)' -> mikrobiyoloji), yoksa Türkçe büyük harfle"""
    for U in (t.upper(), up(t)):
        k = next((k for rx, k in DERSLER if re.search(rx, U)), None)
        if k:
            return k
    return None


def tablo_dersi(n, anahtar):
    return anahtar in low(n) or (anahtar == "pdö" and "pdö" in low(n))


def tur(t):
    """İngilizce başlığın türü: ('exam' | 'uyg' | 'sec' | None, uygulama sınavı mı)"""
    U = t.upper()
    if U.startswith("SERBEST ÇALIŞMA") or U.startswith("ÖĞLE ARASI"):
        return None, False
    if re.search(r"\bEXAM|PRACTICE EVALUATION", U):
        if re.search(r"LABORATORY|PRACTICAL|PRACTICE|APPLICATION", U):
            return "uyg", True
        harf = [c for c in t if c.isalpha()]
        if not re.match(r"^\s*\d+\s*[-.)]", t) and harf and sum(c.isupper() for c in harf) >= 0.8 * len(harf):
            return "exam", False
    if U.startswith("ELECTIVE"):
        return "sec", False
    m = UYG_KELIME.search(t)
    if m and not re.match(r"^\s*\d+\s*[-.)]", t):
        if m.group(0).upper() == "COMMUNICATION SKILLS" and not TOK.search(t):
            return None, False   # grupsuz 'COMMUNICATION SKILLS 2 Movie 1': bütün sınıfın oturumu (ders gibi)
        return "uyg", False
    return None, False


def aile(t):
    """konu anahtarı (grup, sayı, noktalama olmadan): 'LABORATORY SKILLS - Informed Consent İ2' -> 'INFORMEDCONSENT'"""
    t = TOK.sub(" ", t).upper().replace("LABORATORY SKILLS", " ")
    t = re.sub(r"\b(VE|AND)\b", " ", t)   # 'İnjured Transport i1 ve İ3' ile 'İ2' aynı konu
    return re.sub(r"[^A-Z]", "", t)


def parcala(t):
    """başlık -> [(parça başlığı, [eşleşme, …])]; grup anmayan başlık tek parça, grupsuz.
    '(PHYSIOLOGY 1) İ1 - (HISTOLOGY 1) İ2' iki parça; 'İ1 + İ2', 'İ1-İ2', 'İ1-1,İ1-2' tek parçanın grupları."""
    toks = list(TOK.finditer(t))
    if not toks:
        return [(t, [])]
    parts, onceki_son = [], 0
    for m in toks:
        arada = t[onceki_son:m.start()]
        if parts and re.fullmatch(r"[\s+,&/\-–]*(and|ve)?[\s+,&/\-–]*", arada, re.I):
            parts[-1][1].append(m)
        else:
            parts.append([arada, [m]])
        onceki_son = m.end()
    kalan = t[onceki_son:]
    taban = re.split(r"\s*[(\-–]", parts[0][0].strip(), maxsplit=1)[0].strip()
    out = []
    for i, (metin, ms) in enumerate(parts):
        metin = metin.strip(" -–/+\t")
        metin = re.sub(r"\(\s*$", "", metin).strip()
        if i == len(parts) - 1 and re.search(rf"[{HARF}0-9]", kalan) and not re.fullmatch(r"\s*GRUBU?\b.*", kalan, re.I):
            metin = (metin + " " + kalan.strip(" -–)")).strip()
        if i and metin.startswith("(") and taban:
            metin = f"{taban} {metin}"
        metin = re.sub(r"\)\s*\)$", ")", metin)
        anma = t[ms[0].start():ms[-1].end()]
        out.append((f"{metin} {anma}".strip(), ms))
    return out


def ust(a, b):
    """('10:30', '12:20') aralıkları çakışıyor mu"""
    return bool(a[0] and b[0] and a[1] and b[1] and a[0] < b[1] and b[0] < a[1])


def ekle_not(x, t, key="not"):
    if t and t not in (x.get(key) or ""):
        x[key] = (x[key] + " " + t) if x.get(key) else t


_AYLAR = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]


def pdo2_notu(data, st, hedef, tr=False, bugun=None):
    """Dönem 2 PDÖ listesinde olup Dönem 2 öğrenci listesinde olmayan öğrenci (hedef: {numara:
    [(PDÖ grubu, [(gün, başlama, bitiş)])]}) bu dönemin öğrencisiyse: etiket 'teyit:pdo2:<grup>' ve hesabın altında
    grubu ile oturum tarihlerini yazan teyit notu. Dönem 2 PDÖ oturumları bu dönemin programında gösterilmez.
    tr=True: Türkçe Dönem 2 listeleri (öğrenci Türkçe Dönem 3–6'da); değilse İngilizce Tıp Dönem 2.
    Oturumlarının hepsi geçmişte kalan grup için not gösterilmez (bugun: 'YYYY-AA-GG', verilmezse bugün; derleme her saat
    yapıldığı için not, son oturum günü bitince kalkar). Oturumu bilinmeyen grubun notu gösterilir."""
    bugun = bugun or __import__("datetime").datetime.now(__import__("datetime").timezone(__import__("datetime").timedelta(hours=3))).date().isoformat()
    var = {(x.get("g") or [""])[0] for x in data.get("teyit") or []}
    for no, gruplar in hedef.items():
        for g, ses in gruplar:
            if ses and all(d < bugun for d, _, _ in ses):
                continue
            tag = f"teyit:pdo2:{g}"
            if tag not in st[no]:
                st[no] = st[no] + [tag]
            if tag in var:
                continue
            var.add(tag)
            ot = ", ".join(f"{int(d[8:])} {_AYLAR[int(d[5:7]) - 1]} {d[:4]}" + (f" {s}–{e}" if s and e else "") for d, s, e in sorted(ses))
            data.setdefault("teyit", []).append({"g": [tag], "t": (
                f"Numaran {'' if tr else 'İngilizce Tıp '}Dönem 2 PDÖ grup listesinde de var (PDÖ grubu {g}"
                + (f"; oturumlar: {ot}" if ot else "") + f"), ama Dönem 2 {'' if tr else 'İngilizce '}öğrenci listesinde yok. "
                "Bu PDÖ oturumları buradaki programında gösterilmiyor. Katılman gerekip gerekmediğini dönem "
                "koordinatörlüğünden teyit et.")})


def ayni_saat_notu(ev):
    """Ders programında aynı gün, aynı saat aralığına birden çok numaralı teorik ders ('9-…', '14-…') yazılmışsa:
    hangisinin o saatte işleneceği kaynakta belli değil; ikisi de gösterilir, teyit notu düşülür. (Gruplara yazılmış
    uygulama/sınav satırları aynı saatte olabilir; onlara dokunulmaz.)"""
    gun = {}
    for e in ev:
        if e.get("g") or not e.get("s") or not re.match(r"\s*\d{1,3}\s*[-–.]\s*\S", e["t"]):
            continue
        gun.setdefault((e["d"], e["s"], e["e"]), []).append(e)
    for (_, s, b), L in gun.items():
        if len({x["t"] for x in L}) > 1:
            for x in L:
                ekle_not(x, f"Ders programında {s}–{b} saatine {len(L)} ayrı ders yazılmış; hangisinin bu saatte işleneceği "
                            "kaynakta belli değil. Saatini dönem koordinatörlüğünden teyit et.")


CELISKI = ("Ders programı ile uygulama tablosu bu oturum için farklı grup yazıyor (ders programı: {p}; uygulama tablosu: {t}). "
           "İki kaynaktaki kayıt da gösteriliyor; hangisine katılacağını dönem koordinatörlüğünden teyit et.")
YAZIM = ("Ders programında bu oturumun grubu '{p}', uygulama tablosunda '{t}' yazılmış; uygulama tablosuna göre gösteriliyor. "
         "Teyit et.")


def tablodan_al(x, u):
    """birleşen tablo kaydının yerini, eğiticisini, notunu ders programı satırına geçirir. Tablodaki yer dersin genel
    uygulama yeridir: programda yer yoksa ya da 'amfi programına bakınız' yazıyorsa alınır; başlıkta amfide yapılacağı
    yazıyorsa ('Amfide yapılacak … ortak ders') programdaki kalır."""
    u["_es"] = 1
    amfide = re.search(r"AMF[İI]", up(x["t"])) and not re.search(r"AMF[İI]", up(u.get("y") or ""))
    if u.get("y") and (not x.get("y") or "BAKINIZ" in up(x.get("y", ""))) and not amfide:
        x["y"] = u["y"]
    if u.get("hoca") and not x.get("h"):
        x["h"] = u["hoca"]
    if u.get("not"):
        ekle_not(x, u["not"])


class Kume:
    """etiket -> öğrenci kümesi ('*' herkes)"""

    def __init__(self, roster):
        self.roster = roster
        self.hepsi = frozenset(roster)
        self._c = {}

    def __call__(self, tags):
        tags = tuple(sorted(set(tags or [])))
        if tags not in self._c:
            self._c[tags] = self.hepsi if "*" in tags else frozenset(no for no, v in self.roster.items() if any(t in v for t in tags))
        return self._c[tags]


def coz(ms, aile_, uc, big, sub, warn, yer):
    """grup anmaları -> (etiketler, bayraklar). uc: konusu 'İ3' de yazılmış aileler (alt grup)."""
    g, bay = [], set()
    for m in ms:
        n, kucuk = m.group(2), m.group(1) == "i"
        if aile_ in uc and f"i{n}" in sub:
            g.append(f"i{n}")
            bay.add("alt")
        elif f"İ{n}" in big:
            g.append(f"İ{n}")
            if kucuk:
                bay.add("kucuk")
        elif f"i{n}" in sub:
            g.append(f"i{n}")
            bay.add("alt")
        else:
            warn.append(f"programda tanınmayan grup '{m.group(0)}' ({yer})")
            bay.add("bilinmeyen")
    return sorted(set(g)), bay


def birlestir(ev, uy, roster, big, sub, warn, pdo_listesi_var=False):
    """Ders programı satırlarını gruplara ayırır, uygulama tablosuyla birleştirir. -> (olaylar, tablo kayıtları)"""
    K = Kume(roster)
    uc = {aile(b) for e in ev for b, ms in parcala(e["t"]) for m in ms if f"İ{m.group(2)}" not in big}
    tablo = {}
    for u in uy:
        tablo.setdefault(u["d"], []).append(u)

    def ayni_saat(x, kosul=lambda u: True):
        return [u for u in tablo.get(x["d"], []) if ust((x["s"], x["e"]), (u["s"], u["e"])) and kosul(u)]

    out = []
    for e in ev:
        k, us = tur(e["t"])
        parcalar = parcala(e["t"])
        for baslik, ms in parcalar:
            x = dict(e)
            if len(parcalar) > 1:
                x["t"] = baslik
            dk = ders_anahtari(baslik)
            if k:
                x["k"] = k
            if us:
                x["us"] = 1
            if not ms:
                if k == "uyg" and not us and not dk and re.match(r"^\s*LABORATORY SKILLS\b", baslik, re.I):
                    x["k"] = "slot"   # konusuz, grupsuz uygulama saati: tablodaki kayıtlar gösterilir (Türkçe 'UYGULAMA' satırı gibi)
                elif (k == "uyg" or re.search(r"UYGULAMA|LABORATORY|PRACTICE", up(baslik))) and not us and dk:
                    # 'PHYSIOLOGY LABORATORY SKILLS I (TÜM GRUPLAR Amfide …)', 'FİZYOLOJİ UYGULAMA (Amfide …)',
                    # 'UYGULAMA-Telafi -Temel Yaşam Desteği (Tüm Gruplar)': tablodaki 'TÜM GRUPLAR' kaydıyla aynı oturum
                    es = ayni_saat(x, lambda u: u["g"] == ["*"] and not u.get("her") and tablo_dersi(u["n"], dk))
                    for u in es:
                        tablodan_al(x, u)
                    if es:
                        x["k"] = "uyg"
                out.append(x)
                continue
            g, bay = coz(ms, aile(baslik), uc, big, sub, warn, f"{e['d']} {e['s']}")
            anma = ", ".join(m.group(0).replace(" ", "") for m in ms)
            if not g:
                ekle_not(x, f"Programda bu oturum '{anma}' grubuna yazılmış; bu grup öğrenci listesinde yok. "
                            "Katılıp katılmayacağını dönem koordinatörlüğünden teyit et.")
                out.append(x)
                continue
            x["g"] = g
            SP = K(g)
            yorum = ""
            if "alt" in bay:
                hepsi = sorted({m.group(0).replace(" ", "") for e2 in ev for b2, ms2 in parcala(e2["t"]) if aile(b2) == aile(baslik) for m in ms2})
                yorum = (f"Programda bu oturum {', '.join(hepsi)} diye gruplara yazılmış; alt grubuna ({', '.join(g)}) göre "
                         "gösteriliyor. Hangi oturuma katılacağını dönem koordinatörlüğünden teyit et.")
            elif "kucuk" in bay:
                yorum = f"Programda grup küçük harfle '{anma}' yazılmış; genel grubuna ({', '.join(g)}) göre gösteriliyor. Teyit et."
            if dk == "pdö":
                # PDÖ oturumu PDÖ grup listesinden ve uygulama tablosundaki PDÖ satırından gösterilir
                if ayni_saat(x, lambda u: tablo_dersi(u["n"], "pdö")):
                    continue
                x["k"] = "pdo"
                ekle_not(x, "PDÖ oturumu uygulama tablosunda bu saatte yok; ders programına göre gösteriliyor. Teyit et.")
                out.append(x)
                continue
            if not dk:
                # konusu yazılmamış grup satırı ('LABORATORY SKILLS İ1'): tablo aynı saatte bu öğrencilerin hepsine
                # ayrıntılı kayıt veriyorsa tablodaki gösterilir
                kap = ayni_saat(x, lambda u: not u.get("her"))
                if x.get("k") == "uyg" and kap and SP <= frozenset().union(*[K(u["g"]) for u in kap]):
                    continue
                ekle_not(x, yorum)
                out.append(x)
                continue
            T = ayni_saat(x, lambda u: not u.get("her") and tablo_dersi(u["n"], dk))
            ST = frozenset().union(*[K(u["g"]) for u in T]) if T else frozenset()
            tg = sorted({t for u in T for t in u["g"]})
            if T and ST == SP:
                for u in T:
                    tablodan_al(x, u)
            elif T and (ST < SP or SP < ST):
                for u in T:
                    tablodan_al(x, u)
                x["g"] = tg
                ekle_not(x, YAZIM.format(p=anma, t=", ".join(tg)))
            elif T:
                ekle_not(x, yorum)
                ekle_not(x, CELISKI.format(p=", ".join(g), t=", ".join(tg)))
                for u in T:
                    ekle_not(u, CELISKI.format(p=", ".join(g), t=", ".join(u["g"])))
                    u["_cel"] = 1
            else:
                ekle_not(x, yorum)
                if tablo.get(x["d"]) and any(tablo_dersi(u["n"], dk) for u in tablo[x["d"]]):
                    ekle_not(x, "Uygulama tablosunda bu ders bu gün başka saatte yazılı; ders programına göre gösteriliyor. Teyit et.")
            out.append(x)
    kalan = []
    for u in uy:
        if u.pop("_es", None):
            continue
        u.pop("_cel", None)
        kalan.append(u)
    return out, kalan


def pdo_listesi(sheets, warn, pdo_d2):
    """PDÖ grup listesi (bloklar hâlinde, her blokta başlık): 'Grup Adı | Numara | Ad | … | oturumlar' (Dönem 2) ya da
    'Genel Grup | PDÖ Grupları | Numara | Ad | Soyad | oturumlar' (Dönem 1). Grup adı 'İ3' ya da '3.GRUP' ('3').
    -> ({grup: {'ses': [{d, s, e, hoca, y}]}}, {numara: [grup]}, {numara: genel grup})"""
    grid = next(iter(sheets.values()))
    gruplar, ogr, genel = {}, {}, {}
    cols = nc = gc = ggc = None
    G = ""
    for i, r in enumerate(grid):
        bas = next((j for j in range(min(5, len(r))) if low(cell(r, j)) in ("numara", "öğrenci no")), None)
        if bas is not None:
            nc, cols, G = bas, [], ""
            hs = [low(cell(r, j)) for j in range(nc)]
            gc = next((j for j, h in enumerate(hs) if "pdö" in h), None)
            if gc is None:
                gc = next((j for j in range(nc - 1, -1, -1) if "grup" in hs[j]), 0)
            # sonraki blokların başlığında 'Genel Grup' yerine birleşik hücredeki grup ('İ1') yazılı: önceki sütun korunur
            ggc = next((j for j, h in enumerate(hs) if "genel" in h and j != gc), ggc if ggc != gc else None)
            for j in range(nc + 1, len(r)):
                v = cell(r, j)
                d = parse_date(v) if v else None
                s, e = time_range(v) if v else (None, None)
                if d and s and e:
                    cols.append((j, d.isoformat(), s, e))
            if not cols:
                warn.append(f"PDÖ satır {i + 1}: başlıkta tarih/saat okunamadı")
            continue
        if cols is None:
            continue
        v = clean(cell(r, gc))
        m = re.fullmatch(r"[İIi]\s*-?\s*([1-9])", v) if pdo_d2 else re.fullmatch(r"(\d{1,2})\s*\.?\s*GRUP\w*", up(v))
        if m:
            G = ("İ" + m.group(1)) if pdo_d2 else str(int(m.group(1)))
        no = norm_no(cell(r, nc))
        if not re.fullmatch(r"\d{10}", no or ""):
            continue
        if not G:
            warn.append(f"PDÖ satır {i + 1}: grup adı okunamadı")
            continue
        if ggc is not None:
            gg = clean(cell(r, ggc))
            mm = re.fullmatch(r"[İIi]\s*-?\s*([1-9])", gg)
            if mm:
                genel[no] = "İ" + mm.group(1)
        if no in ogr and G not in ogr[no]:
            warn.append(f"PDÖ: bir numara iki gruba yazılmış ({', '.join(ogr[no])} / {G}); ikisi de gösterilir")
        if G not in ogr.setdefault(no, []):
            ogr[no].append(G)
        S = gruplar.setdefault(G, {"ses": {}})
        from .d2 import _pdo_hucre
        for sira, (j, d, s, e) in enumerate(cols):
            hoca, y = _pdo_hucre(r[j] if j < len(r) else None, sira)
            k = (d, s, e)
            if k not in S["ses"]:
                S["ses"][k] = {"d": d, "s": s, "e": e, "hoca": hoca, "y": y}
    for S in gruplar.values():
        S["ses"] = sorted(S["ses"].values(), key=lambda x: (x["d"], x["s"]))
    return gruplar, ogr, genel


def amfi_etiket(am, big, sub, pdo):
    """İngilizce amfi satırı: 'İ-N GRUBU' açık grup (aynı konuda 'İ-3' de yazılmışsa alt grup i1–i3, yoksa genel grup),
    PDÖ satırı o PDÖ grubunun. Etiketli satır yalnız o gruba aittir (Türkçe Dönem 1–2'deki 'g' gibi); grup yazmayan
    satır bütün sınıfın (etiketsiz)."""
    rx = re.compile(r"(?<![A-ZÇĞİÖŞÜ])İ\s*-?\s*(\d)\s*GRUBU")
    konu = lambda T: re.sub(r"[^A-ZÇĞİÖŞÜ]", "", rx.split(T)[-1] if rx.search(T) else T)  # noqa: E731
    uc = {konu(up(a["t"])) for a in am for m in rx.finditer(up(a["t"])) if f"İ{m.group(1)}" not in big}
    for a in am:
        T = up(a["t"])
        ms = rx.findall(T)
        if not ms:
            continue
        tags = []
        for n in ms:
            if "PDÖ" in T and str(n) in pdo:
                tags.append(f"pdo:{n}")
            elif "PDÖ" in T and f"İ{n}" in pdo:
                tags.append(f"pdo:İ{n}")
            elif konu(T) in uc and f"i{n}" in sub:
                tags.append(f"i{n}")
            elif f"İ{n}" in big:
                tags.append(f"İ{n}")
            elif f"i{n}" in sub:
                tags.append(f"i{n}")
        if tags:
            a["g"] = sorted(set(tags))
            if "PDÖ" in T and all(t.startswith("pdo:") for t in tags):
                a["pdo"] = 1
        else:
            a["g"] = ["-"]


YER_KELIME = re.compile(r"SALON|\bKAT\b|AMF[İI]|KÜTÜPHANE|DERSHANE", re.I)


def dilim_duzelt(data):
    """dilim adları tek yazımla ('NERVE AND SENSE I' ve 'Nerve and Sense I' -> 'Nerve and Sense I'); dilim sütununa
    yanlışlıkla yazılmış yer ('Mikrobiyoloji AD Uygulama Salonu …') yer alanına taşınır (yer boşsa)"""
    kayitlar = data.get("events", []) + data.get("uyg", []) + [x for S in (data.get("pdoGroups") or {}).values() for x in S["ses"]]
    for x in kayitlar:
        dl = x.get("dl")
        if not dl:
            continue
        if YER_KELIME.search(up(dl)):
            if not x.get("y"):
                x["y"] = dl
            x.pop("dl")
            continue
        x["dl"] = en_title(dl)
