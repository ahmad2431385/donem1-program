"""İngilizce Tıp Dönem 2: öğrenci listesi (genel grup İ1/İ2, genel alt grup i1–i3), ders programı ('CLASS 2'),
uygulama tablosu, PDÖ grup listesi (İ1–İ8), amfi.

Kaynaktaki grup yazımı ve okunuşu (emin olunamayan her yorumda öğrenciye "teyit et" notu düşülür):
- Öğrenci listesi: 'Genel Grup' İ1/İ2 ve 'Genel Alt Grup' i1–i3; ikisi iç içe değildir (i2'nin bir kısmı İ1'de, bir kısmı İ2'de).
- Ders programı: 'İ1', 'İ2' genel gruptur (uygulamalar iki oturumda yapılır); 'İ1 + İ2' ikisi; 'İ1-1' genel grubun
  1. oturumu. Aynı konunun 'İ3'ü de yazılmışsa (ör. Informed Consent İ1/İ2/İ3) o konudaki numaralar alt gruptur (i1–i3).
  Küçük harfle 'i2', uygulama tablosunda aynı saatte aynı gruba yazılmışsa genel gruptur.
  Tek satırda iki grubun iki ayrı uygulaması ('(PHYSIOLOGY 1) İ1 - (HISTOLOGY AND EMBRYOLOGY 1) İ2') ikiye ayrılır.
- Uygulama tablosu (Türkçe Dönem 2 düzeni, d2.uygulama): 'i1', 'i2' genel gruptur (tabloda yalnız iki grup var; üç alt
  grup olsaydı i3 hiç uygulama almazdı), 'i1+i2' ikisi, 'TÜM GRUPLAR', '*' (o saatte başka uygulamaya yazılmamış grup).
  Ders programındaki uygulama satırı tabloda aynı saatte, aynı derste, aynı grupta varsa tek kayıt olur (salonu tablodan).
- PDÖ listesi: 'İ1'…'İ8' PDÖ gruplarıdır (genel gruptan bağımsız): öğrenciye 'pdo:İ3' etiketi.
- Diseksiyon: programda aynı gün üç saatte yazılır; hangi alt grubun hangi saatte olduğu kaynakta yok: hepsi gösterilir.
Ders adları kaynaktaki gibi (İngilizce) kalır; yalnız dolgu ifadeleri sayfanın diline çevrilir (e45.dolgu).
"""
import re
from collections import Counter

from . import d2
from .common import cell, clean, low, up, norm_no, ders_rows, amfi_rows, en_title, time_range, parse_date, KaynakHatasi
from .e45 import dolgu

# ders programındaki uygulama dersinin adı -> uygulama tablosundaki adı
DERS = {"PHYSIOLOGY": "fizyoloji", "HISTOLOGY": "histoloji", "BIOCHEMISTRY": "biyokimya", "MICROBIOLOGY": "mikrobiyoloji",
        "PATHOLOGY": "patoloji", "ANATOMY": "anatomi"}
# grup anması: 'İ1', 'İ 2', 'İ1-1', 'i2', 'I2' (önünde harf/rakam yok, ardında rakam yok). 'I' ve 'i' yalnız rakama
# bitişikse sayılır: Roma rakamı ('CIRCULATION I') ya da kelime içi harf grup sanılmaz.
TOK = re.compile(r"(?<![A-Za-zÇĞİÖŞÜçğıöşü0-9])(İ ?|I|i)([1-9])(?:\s*-\s*([1-9]))?(?![0-9])")
HARF = "A-Za-zÇĞİÖŞÜçğıöşü"


def _etiket(v, buyuk):
    m = re.fullmatch(r"[İIi]\s*-?\s*([1-9])", clean(v))
    return (("İ" if buyuk else "i") + m.group(1)) if m else ""


def students(sheets, warn):
    """{numara: ['İ1', 'i2']} (genel grup, alt grup). Birleşik/boş grup hücresi bir üstteki grupla doldurulur."""
    out = {}
    for grid in sheets.values():
        hdr, G, S = None, "", ""
        for r in grid:
            if hdr is None:
                hdr = next((j for j in range(min(5, len(r))) if low(cell(r, j)).startswith("öğrenci no")), None)
                continue
            no = norm_no(cell(r, hdr))
            if not re.fullmatch(r"\d{10}", no or ""):
                continue
            G = _etiket(cell(r, 0), True) or G
            S = _etiket(cell(r, 1), False) or S
            if not G or not S:
                warn.append("öğrenci listesinde genel grubu ya da alt grubu okunamayan satır var")
            rec = [x for x in (G, S) if x]
            if no in out and out[no] != rec:
                raise KaynakHatasi("ogrenci", "bir numara listede iki farklı gruba yazılmış")
            out[no] = rec
    return out


def program(sheets):
    ad = next((n for n in sheets if re.sub(r"\s+", "", up(n)).startswith("CLASS")), None)
    if ad is None:
        raise KaynakHatasi("ders", "ders programı sayfası ('CLASS 2') bulunamadı")
    rows = [list(r or []) for r in sheets[ad]]
    for r in rows[:15]:   # İngilizce başlık: 'Start Date' (ders_rows 'TARİH' başlığını arar)
        for j in range(min(3, len(r))):
            if low(cell(r, j)) in ("start date", "date"):
                r[j] = "TARİH"
    ev = ders_rows(rows)
    for e in ev:
        e.pop("g", None)   # Türkçe grup anması kuralı ('A-B GRUBU') İngilizce başlığa uygulanmaz
        e["t"] = dolgu(e["t"])
    return ev


def tur(t):
    """İngilizce başlığın türü: ('exam' | 'uyg' | 'sec' | None, uygulama sınavı mı)"""
    U = t.upper()
    if U.startswith("SERBEST ÇALIŞMA") or U.startswith("ÖĞLE ARASI"):
        return None, False
    if re.search(r"\bEXAM", U):
        if re.search(r"LABORATORY|PRACTICAL|PRACTICE", U):
            return "uyg", True
        harf = [c for c in t if c.isalpha()]
        if not re.match(r"^\s*\d+\s*[-.)]", t) and harf and sum(c.isupper() for c in harf) >= 0.8 * len(harf):
            return "exam", False
    if U.startswith("ELECTIVE"):
        return "sec", False
    if re.search(r"DISSECTION|LABORATORY SKILLS|INFORMED CONSENT", U) or TOK.search(t):
        return "uyg", False
    return None, False


def _aile(t):
    """konu anahtarı (grup, sayı, noktalama olmadan): 'LABORATORY SKILLS - Informed Consent İ2' -> 'INFORMEDCONSENT'"""
    t = TOK.sub(" ", t).upper().replace("LABORATORY SKILLS", " ")
    return re.sub(r"[^A-Z]", "", t)


def parcala(t):
    """başlık -> [(parça başlığı, [eşleşme, …])]; grup anmayan başlık tek parça, grupsuz"""
    toks = list(TOK.finditer(t))
    if not toks:
        return [(t, [])]
    parts, onceki_son = [], 0
    for m in toks:
        arada = t[onceki_son:m.start()]
        if parts and re.fullmatch(r"[\s+,&/]*(and|ve)?[\s+,&/]*", arada, re.I):
            parts[-1][1].append(m)
        else:
            parts.append([arada, [m]])
        onceki_son = m.end()
    kalan = t[onceki_son:]
    taban = re.split(r"\s*[(\-–]", parts[0][0].strip(), maxsplit=1)[0].strip()
    out = []
    for i, (metin, ms) in enumerate(parts):
        metin = metin.strip(" -–\t")
        metin = re.sub(r"\(\s*$", "", metin).strip()
        if i == len(parts) - 1 and re.search(rf"[{HARF}0-9]", kalan):
            metin = (metin + " " + kalan.strip(" -–)")).strip()
        if i and metin.startswith("(") and taban:
            metin = f"{taban} {metin}"
        metin = re.sub(r"\)\s*\)$", ")", metin)
        anma = t[ms[0].start():ms[-1].end()]
        out.append((f"{metin} {anma}".strip(), ms))
    return out


def _uyg_grup(v):
    return sorted({f"İ{n}" for n in re.findall(rf"(?<![{HARF}0-9])[İIi]\s*-?\s*([1-9])(?![0-9])", v)})


def _ust(a, b):
    """'10:30', '12:20' aralıkları çakışıyor mu"""
    return a[0] and b[0] and a[1] and b[1] and a[0] < b[1] and b[0] < a[1]


def _ekle_not(x, key, t):
    if t and t not in (x.get(key) or ""):
        x[key] = (x[key] + " " + t) if x.get(key) else t


CELISKI = ("Ders programı ile uygulama tablosu bu oturum için farklı grup yazıyor (ders programı: {p}; uygulama tablosu: {t}). "
           "İki kaynaktaki kayıt da gösteriliyor; hangisine katılacağını dönem koordinatörlüğünden teyit et.")


def gruplar_ve_uygulamalar(ev, uy, big, sub, alt_genel, warn):
    """Ders programı satırlarını gruplara ayırır, uygulama tablosuyla birleştirir. -> (olaylar, tablo kayıtları)"""
    # konusu 'İ3' de yazılan uygulamalar alt gruptur (genel grup yalnız İ1/İ2)
    uc = {_aile(e["t"]) for e in ev for m in TOK.finditer(e["t"]) if f"İ{m.group(2)}" not in big}
    tablo = {}   # (gün) -> tablo kayıtları
    for u in uy:
        tablo.setdefault(u["d"], []).append(u)
    out = []
    for e in ev:
        k, us = tur(e["t"])
        parcalar = parcala(e["t"])
        for baslik, ms in parcalar:
            x = dict(e)
            if len(parcalar) > 1:
                x["t"] = baslik
            if k:
                x["k"] = k
            if us:
                x["us"] = 1
            if not ms:
                ders = next((v for k_, v in DERS.items() if k_ in e["t"].upper()), None)
                if k == "uyg" and not us and ders:
                    # 'PHYSIOLOGY LABORATORY SKILLS I (TÜM GRUPLAR Amfide …)': tablodaki 'TÜM GRUPLAR' kaydıyla aynı oturum
                    for u in tablo.get(x["d"], []):
                        if u["g"] == ["*"] and _ust((x["s"], x["e"]), (u["s"], u["e"])) and low(u["n"]).startswith(ders):
                            u["_es"] = 1
                            if u.get("y") and (not x.get("y") or "BAKINIZ" in up(x.get("y", ""))):
                                x["y"] = u["y"]
                out.append(x)
                continue
            aile = _aile(e["t"])
            g, notlar = [], []
            for m in ms:
                n, kucuk = m.group(2), m.group(1) == "i"
                if aile in uc and f"i{n}" in sub:
                    g.append(f"i{n}")
                    notlar.append("alt")
                elif f"İ{n}" in big:
                    g.append(f"İ{n}")
                    if kucuk:
                        notlar.append("kucuk")
                elif f"i{n}" in sub:
                    g.append(f"i{n}")
                    notlar.append("alt")
                else:
                    warn.append(f"programda tanınmayan grup '{m.group(0)}' ({e['d']} {e['s']}): herkese gösterilir")
                    g = []
                    notlar.append("bilinmeyen")
                    break
            if not g:
                _ekle_not(x, "not", f"Programda bu oturum '{TOK.search(baslik).group(0)}' grubuna yazılmış; bu grup öğrenci listesinde yok. "
                                    "Katılıp katılmayacağını dönem koordinatörlüğünden teyit et.")
                out.append(x)
                continue
            x["g"] = sorted(set(g))
            # uygulama tablosunda aynı gün, aynı saatte, aynı derste kayıt
            ders = next((v for k_, v in DERS.items() if k_ in baslik.upper()), None)
            genel = set()
            for t_ in x["g"]:
                genel |= {t_} if t_ in big else alt_genel.get(t_, set())
            es = [u for u in tablo.get(x["d"], []) if not u.get("her") and _ust((x["s"], x["e"]), (u["s"], u["e"]))
                  and ders and low(u["n"]).startswith(ders) and (u["g"] == ["*"] or genel & set(u["g"]))]
            for u in es:
                u["_es"] = 1
                if u.get("y") and (not x.get("y") or "BAKINIZ" in up(x.get("y", ""))):
                    x["y"] = u["y"]
            tg = set()
            for u in es:
                tg |= set(big) if u["g"] == ["*"] else set(u["g"])
            dogrulandi = bool(es) and tg == genel
            # aynı gün aynı derste tabloda başka gruba yazılmış kayıt (iki belge farklı grup yazıyor)
            baska = sorted({t_ for u in tablo.get(x["d"], []) if not u.get("her") and ders and low(u["n"]).startswith(ders)
                            and _ust((x["s"], x["e"]), (u["s"], u["e"])) for t_ in u["g"]} - genel) if ders else []
            if "alt" in notlar:
                anma = ", ".join(sorted({m.group(0).replace(" ", "") for e2 in ev if _aile(e2["t"]) == aile for m in TOK.finditer(e2["t"])}))
                _ekle_not(x, "not", f"Programda bu oturum {anma} diye üç gruba yazılmış; alt grubuna ({', '.join(x['g'])}) göre "
                                    "gösteriliyor. Hangi oturuma katılacağını dönem koordinatörlüğünden teyit et.")
            elif "kucuk" in notlar and not dogrulandi:
                _ekle_not(x, "not", f"Programda grup küçük harfle '{ms[0].group(0)}' yazılmış; genel grubuna ({', '.join(x['g'])}) göre "
                                    "gösteriliyor. Teyit et.")
            elif ders and (baska or (tablo.get(x["d"]) is not None and not dogrulandi)):
                # iki belge bu oturum için farklı grup yazıyor (ya da tabloda bu saatte bu ders yok)
                _ekle_not(x, "not", CELISKI.format(p=", ".join(x["g"]), t=", ".join(baska) if baska else "yok"))
            out.append(x)
    kalan = []
    for u in uy:
        if u.pop("_es", None):
            continue
        if not u.get("her") and u["g"] != ["*"]:
            # tabloda olup programda aynı saatte bu gruba yazılmamış uygulama: tablodaki gibi gösterilir, not düşülür
            ders = next((k_ for k_, v in DERS.items() if low(u["n"]).startswith(v)), None)
            ayni = [x for x in out if x["d"] == u["d"] and x.get("k") == "uyg" and _ust((x["s"], x["e"]), (u["s"], u["e"]))
                    and ders and ders in x["t"].upper() and x.get("g")]
            if ayni:
                pg = sorted({t_ for x in ayni for t_ in x["g"]})
                u["not"] = CELISKI.format(p=", ".join(pg), t=", ".join(u["g"]))
            elif any(x["d"] == u["d"] and x.get("k") == "uyg" and _ust((x["s"], x["e"]), (u["s"], u["e"])) for x in out):
                u["not"] = "Ders programında bu saatte başka bir oturum yazılı; uygulama tablosuna göre gösteriliyor. Teyit et."
        kalan.append(u)
    return out, kalan


def diseksiyon(ev):
    """aynı gün aynı adla birden çok saatte yazılan diseksiyon: hangi saatin kimin olduğu kaynakta yok, not düşülür"""
    gun = {}
    for e in ev:
        if "DISSECTION" in e["t"].upper() and not e.get("g"):
            gun.setdefault((e["d"], e["t"]), []).append(e)
    for (_, _), L in gun.items():
        if len(L) > 1:
            saat = ", ".join(sorted({x["s"] for x in L if x.get("s")}))
            for x in L:
                _ekle_not(x, "not", f"Diseksiyon programda aynı gün {len(L)} ayrı saatte ({saat}) yazılı; hangi saatin senin grubuna "
                                    "ait olduğu kaynakta yok. Saatini Anatomi AD'den ya da dönem koordinatörlüğünden teyit et.")


def pdo_listesi(sheets, warn):
    """'Grup Adı | Numara | Ad | … | oturum tarihleri' (bloklar hâlinde, her blokta başlık). Gruplar 'İ1'…'İ8'.
    -> ({'İ1': {'ses': [{d, s, e, hoca, y}]}}, {numara: ['İ1']})"""
    grid = next(iter(sheets.values()))
    gruplar, ogr, cols, nc, G = {}, {}, None, None, ""
    for i, r in enumerate(grid):
        bas = next((j for j in range(min(4, len(r))) if low(cell(r, j)) in ("numara", "öğrenci no")), None)
        if bas is not None:
            nc, cols, G = bas, [], ""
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
        G = _etiket(cell(r, 0), True) or G
        no = norm_no(cell(r, nc))
        if not re.fullmatch(r"\d{10}", no or ""):
            continue
        if not G:
            warn.append(f"PDÖ satır {i + 1}: grup adı okunamadı")
            continue
        if no in ogr and G not in ogr[no]:
            warn.append(f"PDÖ: bir numara iki gruba yazılmış ({', '.join(ogr[no])} / {G}); ikisi de gösterilir")
        if G not in ogr.setdefault(no, []):
            ogr[no].append(G)
        S = gruplar.setdefault(G, {"ses": {}})
        for sira, (j, d, s, e) in enumerate(cols):
            hoca, y = d2._pdo_hucre(r[j] if j < len(r) else None, sira)
            k = (d, s, e)
            if k not in S["ses"]:
                S["ses"][k] = {"d": d, "s": s, "e": e, "hoca": hoca, "y": y}
    for S in gruplar.values():
        S["ses"] = sorted(S["ses"].values(), key=lambda x: (x["d"], x["s"]))
    return gruplar, ogr


def amfi_etiket(am, big, sub, pdo):
    """İngilizce Dönem 2 amfi satırı: 'İ-1 GRUBU' genel grup (yoksa alt grup), PDÖ satırı o PDÖ grubunun; grup yazmayan
    satır bütün sınıfın (etiketsiz, Türkçe Dönem 2 satırları gibi)."""
    for a in am:
        T = up(a["t"])
        m = re.search(r"(?<![A-ZÇĞİÖŞÜ])İ\s*-?\s*(\d)\s*GRUBU", T)
        if not m:
            continue
        n = m.group(1)
        if "PDÖ" in T and f"İ{n}" in pdo:
            a["g"], a["pdo"] = [f"pdo:İ{n}"], 1
        elif f"İ{n}" in big:
            a["lg"] = [f"İ{n}"]
        elif f"i{n}" in sub:
            a["lg"] = [f"i{n}"]
        else:
            a["lg"] = ["-"]


def build(src):
    warn = []
    st = students(src["ogrenci"], warn)
    if not st:
        raise KaynakHatasi("ogrenci", "öğrenci listesi okunamadı ('Öğrenci No' başlığı yok)")
    big = sorted({t for v in st.values() for t in v if t.startswith("İ")})
    sub = sorted({t for v in st.values() for t in v if t.startswith("i")})
    alt_genel = {}
    for v in st.values():
        for s in v:
            if s.startswith("i"):
                alt_genel.setdefault(s, set()).update(t for t in v if t.startswith("İ"))
    ev = program(src["ders"])
    uyg_grid = next(iter(src["uyg"].values())) if isinstance(src["uyg"], dict) else src["uyg"]
    uy, w = d2.uygulama(uyg_grid, gruplar=big, grup_oku=_uyg_grup, baslik=en_title)
    warn += w
    for u in uy:
        if u["g"] != ["*"] and not set(u["g"]) <= set(big):
            warn.append(f"uygulama tablosunda tanınmayan grup {u['g']} ({u['d']} {u['n']})")
    uy = [u for u in uy if u["g"]]
    ev, uy = gruplar_ve_uygulamalar(ev, uy, set(big), set(sub), alt_genel, warn)
    diseksiyon(ev)
    week, am = amfi_rows(src["amfi"], 2, warn=warn, dil="en")
    data = {"v": 1, "donem": 2, "en": True, "amfiWeek": week, "events": ev, "uyg": uy, "amfi": am,
            "groups": {"g": big, "a": sub}}
    n_pdo, pdo_g = 0, {}
    if src.get("pdo"):
        try:
            pdo_g, ogr = pdo_listesi(src["pdo"], warn)
            eslesen = {no: g for no, g in ogr.items() if no in st}
            if len(eslesen) < 0.6 * len(st) or len(pdo_g) < 4:
                raise ValueError(f"PDÖ listesinden {len(eslesen)} öğrenci ve {len(pdo_g)} grup okundu")
            for S in pdo_g.values():
                for x in S["ses"]:
                    # oturumun dilimi: yakın günlerin derslerindeki dilim (anatomi/diseksiyon satırları başka dilimden olabilir)
                    gun = Counter(e["dl"] for e in ev if e.get("dl") and "ANATOM" not in up(e.get("ad", "") + " " + e["t"])
                                  and abs((parse_date(e["d"]) - parse_date(x["d"])).days) <= 7)
                    if gun:
                        x["dl"] = gun.most_common(1)[0][0]
                    serbest = [e for e in ev if e["d"] == x["d"] and _ust((e["s"], e["e"]), (x["s"], x["e"]))
                               and e["t"].upper().startswith("SERBEST")]
                    if serbest:
                        x["not"] = ("Ders programında bu saat serbest çalışma olarak görünüyor; PDÖ oturumu PDÖ grup listesinden "
                                    "alındı. Tarihini ve saatini teyit et.")
            for no, gs in eslesen.items():
                st[no] = st[no] + [f"pdo:{g}" for g in gs]
            # listede olmayan öğrenciler: PDÖ saatinde "grubun listede yok" kaydı (teyit notuyla)
            yok = [no for no in st if no not in eslesen]
            if yok:
                for no in yok:
                    st[no] = st[no] + ["teyit:pdo"]
                oturum = sorted({(x["d"], x["s"], x["e"], x.get("dl", "")) for S in pdo_g.values() for x in S["ses"]})
                for d, s, e, dl in oturum:
                    uy.append({"d": d, "s": s, "e": e, "n": "PDÖ", "ttl": "PDÖ oturumu · PDÖ grubun listede yok", "hoca": "",
                               "g": ["teyit:pdo"], "y": "", "dl": dl,
                               "not": "PDÖ grup listesinde numaran yok. Hangi PDÖ grubunda olduğunu dönem koordinatörlüğünden teyit et."})
                warn.append(f"{len(yok)} öğrenci PDÖ listesinde yok; PDÖ saatinde teyit notu gösterilecek")
            data["pdoGroups"] = pdo_g
            n_pdo = len(eslesen)
            if len(ogr) > len(eslesen):
                warn.append(f"PDÖ listesindeki {len(ogr) - len(eslesen)} numara Dönem 2 İngilizce öğrenci listesinde yok")
        except Exception as ex:  # noqa: BLE001
            data["_pdo_hata"] = str(ex)[:200]
            warn.append("PDÖ listesi kullanılamadı: " + str(ex)[:160])
    amfi_etiket(am, set(big), set(sub), set(pdo_g))
    for e in ev:
        for k in ("h", "ad", "y", "dl"):
            if not e.get(k):
                e.pop(k, None)
    bilinmeyen = sorted({g for e in ev for g in e.get("g", []) if g not in big and g not in sub})
    if bilinmeyen:
        warn.append("programda öğrenci listesinde olmayan grup etiketleri: " + ", ".join(bilinmeyen))
    stats = {"students": len(st), "events": len(ev), "uyg": len(uy), "amfi": len(am), "pdo": n_pdo,
             "groups": len(big) + len(sub)}
    # İngilizce Dönem 2: ~110 öğrenci, ~1200 ders satırı, 2 genel + 3 alt grup, ~40 uygulama tablosu kaydı
    need = {"students": 80, "events": 900, "uyg": 20, "groups": 5}
    return data, st, stats, need, warn
