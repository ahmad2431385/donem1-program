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
from .common import cell, clean, low, up, norm_no, ders_rows, amfi_rows, en_title, parse_date, KaynakHatasi
from .e45 import dolgu
from .eng import HARF, birlestir, ekle_not, dilim_duzelt, ust, pdo_listesi, amfi_etiket, ayni_saat_notu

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


def program(sheets, donem=2):
    ad = next((n for n in sheets if re.sub(r"\s+", "", up(n)).startswith("CLASS")), None)
    if ad is None:
        raise KaynakHatasi("ders", f"ders programı sayfası ('CLASS {donem}') bulunamadı")
    rows = [list(r or []) for r in sheets[ad]]
    for r in rows[:15]:   # İngilizce başlık: 'Start Date' (ders_rows 'TARİH' başlığını arar)
        for j in range(min(3, len(r))):
            if low(cell(r, j)) in ("start date", "date"):
                r[j] = "TARİH"
    ev = ders_rows(rows, aralik=True)
    for e in ev:
        e.pop("g", None)   # Türkçe grup anması kuralı ('A-B GRUBU') İngilizce başlığa uygulanmaz
        e["t"] = dolgu(e["t"])
        # 'Dönem 2 (Dönem Sınavı)': o saatte başka dönemin sınavı var, bu dönemin dersi yok (Türkçe programlardaki
        # 'SERBEST ÇALIŞMA (Dönem 2 sınavı)' satırı gibi)
        m = re.fullmatch(r"D[öÖoO]nem\s*-?\s*(\d)\s*\(\s*D[öÖoO]nem\s+S[ıIiİ]nav[ıIiİ]?\s*\)", e["t"].strip())
        if m and int(m.group(1)) != donem:
            e["t"] = f"SERBEST ÇALIŞMA (Dönem {m.group(1)} sınavı)"
    ayni_saat_notu(ev)
    return ev


def _uyg_grup(v):
    return sorted({f"İ{n}" for n in re.findall(rf"(?<![{HARF}0-9])[İIi]\s*-?\s*([1-9])(?![0-9])", v)})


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
                ekle_not(x, f"Diseksiyon programda aynı gün {len(L)} ayrı saatte ({saat}) yazılı; hangi saatin senin grubuna "
                                    "ait olduğu kaynakta yok. Saatini Anatomi AD'den ya da dönem koordinatörlüğünden teyit et.")


def build(src):
    warn = []
    st = students(src["ogrenci"], warn)
    if not st:
        raise KaynakHatasi("ogrenci", "öğrenci listesi okunamadı ('Öğrenci No' başlığı yok)")
    big = sorted({t for v in st.values() for t in v if t.startswith("İ")})
    sub = sorted({t for v in st.values() for t in v if t.startswith("i")})
    ev = program(src["ders"])
    uyg_grid = next(iter(src["uyg"].values())) if isinstance(src["uyg"], dict) else src["uyg"]
    uy, w = d2.uygulama(uyg_grid, gruplar=big, grup_oku=_uyg_grup, baslik=en_title)
    warn += w
    for u in uy:
        if u["g"] != ["*"] and not set(u["g"]) <= set(big):
            warn.append(f"uygulama tablosunda tanınmayan grup {u['g']} ({u['d']} {u['n']})")
    uy = [u for u in uy if u["g"]]
    ev, uy = birlestir(ev, uy, st, set(big), set(sub), warn)
    diseksiyon(ev)
    week, am = amfi_rows(src["amfi"], 2, warn=warn, dil="en")
    data = {"v": 1, "donem": 2, "en": True, "amfiWeek": week, "events": ev, "uyg": uy, "amfi": am,
            "groups": {"g": big, "a": sub}}
    n_pdo, pdo_g = 0, {}
    if src.get("pdo"):
        try:
            pdo_g, ogr, _ = pdo_listesi(src["pdo"], warn, pdo_d2=True)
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
                    serbest = [e for e in ev if e["d"] == x["d"] and ust((e["s"], e["e"]), (x["s"], x["e"]))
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
            # PDÖ listesinde olup Dönem 2 İngilizce öğrenci listesinde olmayan numaralar (ör. Dönem 2 PDÖ'sünü tekrar
            # alan üst dönem öğrencisi): build_all, öğrencinin kayıtlı olduğu İngilizce dönemde teyit notu gösterir.
            # Geçici alandır; build_all hemen siler, numara hiçbir dosyaya yazılmaz.
            data["_pdo_disi"] = {no: [(g, [(x["d"], x["s"], x["e"]) for x in pdo_g[g]["ses"]]) for g in gs if g in pdo_g]
                                 for no, gs in ogr.items() if no not in st}
            if len(ogr) > len(eslesen):
                warn.append(f"PDÖ listesindeki {len(ogr) - len(eslesen)} numara Dönem 2 İngilizce öğrenci listesinde yok")
        except Exception as ex:  # noqa: BLE001
            data["_pdo_hata"] = str(ex)[:200]
            warn.append("PDÖ listesi kullanılamadı: " + str(ex)[:160])
    amfi_etiket(am, set(big), set(sub), set(pdo_g))
    dilim_duzelt(data)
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
