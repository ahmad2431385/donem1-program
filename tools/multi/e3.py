"""İngilizce Tıp Dönem 3: İngilizce ders programı ('İNG' sayfası; Türkçe Dönem 3 ile aynı düzen) + uygulamalar.

İngilizce Tıp Dönem 3 öğrencileri Türkçe Dönem 3 öğrenci listesinde A grubunda (A1–A4 alt grupları; A4'te Türkçe Tıp
öğrencileriyle birlikte) yazılı; ayrı bir İngilizce liste yok. Numaraları '0102' ile başlar (Türkçe Tıp '0101').
Uygulamaları (hasta başı, öğretim üyesi uygulaması, patoloji/mikrobiyoloji) Türkçe Dönem 3'ün grup tablolarından gelir:
İngilizce programdaki uygulama saatleri Türkçe 3A programındakilerle örtüşür. Bu yüzden Türkçe Dönem 3 derleyicisi
(d3.build) aynı kaynaklarla çalıştırılır; öğrencilerin alt gruplarının uygulama kayıtları alınır, İngilizce programdaki
uygulama satırları Türkçe karşılıklarına çevrilir:
- 'Practice with the patient-3 A Grubu (İç H.) B Grubu (ÇSvH)' -> 'Hasta Başı Uygulaması · İç Hastalıkları' (grup grup;
  bölüm ve konu Türkçe programın ve hasta başı tablosunun okunuşundan)
- 'Practice with clinical tutor 4' -> 'UYGULAMA · Öğretim üyesi uygulaması' (öğrencinin alt grubunun kaydı gösterilir)
- 'Practice (Pathology / Microbiology)' -> 'UYGULAMA · Patoloji / Mikrobiyoloji'
İki program arasında saat, gün ya da bölüm farkı olan her satıra öğrenciye "teyit et" notu düşülür.
"""
import copy
import re

from . import d3
from .common import cell, low, up, tr_title, norm_no, ders_rows, amfi_rows, KaynakHatasi
from .e45 import dolgu
from .eng import ekle_not, dilim_duzelt, ayni_saat_notu

TR_KAYNAK = ("ogrenci", "ders_A", "ders_B", "hastabasi_A", "hastabasi_B", "mikpat_liste", "mikpat_prog", "ogruye_A", "ogruye_B")
ALT = re.compile(r"(?<![A-Za-zÇĞİÖŞÜçğıöşü0-9])([AB])\s*-?\s*([1-8])(?![0-9])")
OU = "UYGULAMA · Öğretim üyesi uygulaması"
PM = "UYGULAMA · Patoloji / Mikrobiyoloji"
HB = "Hasta Başı Uygulaması"


def _ilk(v):
    return next(iter(v.values())) if isinstance(v, dict) else v


def ingilizce_mi(no):
    return str(no).startswith("0102")


def tur(t):
    """İngilizce program satırının uygulama türü: 'hb' | 'ou' | 'pm' | None"""
    U, T = t.upper(), up(t)
    if U.startswith("PRACTICE WITH THE PATIENT") or T.startswith("HASTA BAŞI"):
        return "hb"
    if U.startswith("PRACTICE WITH CLINICAL TUTOR") or T.startswith("ÖĞRETİM ÜYESİ UYGULAMA"):
        return "ou"
    if re.match(r"^PRACTICE\s*\(\s*PATHOLOGY", U) or re.match(r"^UYGULAMA\s*\(\s*PATOLOJİ", T):
        return "pm"
    return None


def program(sheets):
    grid = next((g for n, g in sheets.items() if "İNG" in up(n)), None) if isinstance(sheets, dict) else sheets
    if grid is None:
        grid = _ilk(sheets)
    rows = [list(r or []) for r in grid]
    for r in rows[:15]:   # İngilizce başlık 'DATE' (ders_rows 'TARİH' başlığını arar)
        for j in range(min(3, len(r))):
            if low(cell(r, j)) in ("date", "start date"):
                r[j] = "TARİH"
    ev = ders_rows(rows, aralik=True)
    if not ev:
        raise KaynakHatasi("ders", "İngilizce Dönem 3 ders programı okunamadı ('DATE' başlığı yok)")
    for e in ev:
        e["t"] = dolgu(e["t"])
    ayni_saat_notu(ev)
    return ev


def _saat(x):
    return f"{x['s']}–{x['e']}"


def _ortusur(a, b):
    return bool(a["s"] and b["s"] and a["e"] and b["e"] and a["s"] < b["e"] and b["s"] < a["e"])


def build(src):
    warn = []
    # ---- Türkçe Dönem 3 (öğrenci listesi, uygulama tabloları, hasta başı, patoloji/mikrobiyoloji)
    tr_src = {k: (_ilk(src[k]) if k in ("ogrenci", "ders_A", "ders_B") else src[k]) for k in TR_KAYNAK}
    tr_src["amfi"] = src["amfi"]
    tr, tr_st, _, _, _ = d3.build(tr_src)   # (Türkçe Dönem 3'ün uyarıları kendi raporunda)
    st = {no: list(t) for no, t in tr_st.items() if ingilizce_mi(no)}
    if not st:
        raise KaynakHatasi("ogrenci", "Türkçe Dönem 3 listesinde İngilizce Tıp öğrencisi ('0102…') bulunamadı")
    # İngilizce Tıp sayfasındaki patoloji/mikrobiyoloji listesi: Türkçe listede grubu olmayan öğrenci için
    if src.get("mikpat_liste_en"):
        for r in _ilk(src["mikpat_liste_en"]):
            no, g = norm_no(r[0] if r else None), up(cell(r, 3))
            if no in st and re.fullmatch(r"[AB][12]", g):
                var = next((t for t in st[no] if t.startswith("mp:")), None)
                if not var:
                    st[no].append("mp:" + g)
                elif var != "mp:" + g:
                    st[no].append("teyit:mpfark")
    for no, t in st.items():
        if not any(x.startswith("mp:") for x in t):
            t.append("teyit:mp")
    tags = {t for v in st.values() for t in v}
    buyuk = sorted(t for t in tags if t in ("A", "B"))
    n_b = sum(1 for v in st.values() if "B" in v)
    if n_b:
        warn.append(f"{n_b} İngilizce Tıp öğrencisi Türkçe listede B grubunda; B grubunun uygulamaları gösterilir")

    # ---- uygulama kayıtları: öğrencilerin alt gruplarınınki
    uy = [copy.deepcopy(u) for u in tr["uyg"] if set(u["g"]) & tags]
    tr_ev = [e for e in tr["events"] if e.get("g") and e["g"][0] in buyuk]

    def tr_satir(G, d, t0):
        return [e for e in tr_ev if e["g"] == [G] and e["d"] == d and e["t"].startswith(t0)]

    # ---- İngilizce ders programı
    ev = []
    for x in program(src["ders"]):
        k = tur(x["t"])
        U = x["t"].upper()
        if k == "hb":
            for G in buyuk:
                y = dict(x, g=[G])
                lab = d3.hb_label(x["t"], G)
                trs = tr_satir(G, x["d"], HB)
                if trs:
                    t0 = next((e for e in trs if _ortusur(e, x)), trs[0])
                    y.update({"t": t0["t"], "h": "", "ad": "", "y": ""})
                    if t0.get("kon"):
                        y["kon"] = t0["kon"]
                    bolum = t0["t"].split("· ", 1)[-1]
                    if lab and d3.DEPT[lab] != bolum:
                        ekle_not(y, f"İngilizce programda bu gün {G} grubu için {d3.DEPT[lab]} yazıyor; Türkçe 3{G} programına ve "
                                    f"hasta başı tablosuna göre {bolum} gösteriliyor. Hangi bölümde olduğunu teyit et.")
                    if (t0["s"], t0["e"]) != (x["s"], x["e"]):
                        ekle_not(y, f"Saat iki programda farklı yazılmış (İngilizce program: {_saat(x)}; Türkçe 3{G} programı: "
                                    f"{_saat(t0)}). Teyit et.")
                else:
                    y.update({"t": f"{HB} · {d3.DEPT.get(lab, 'İç H. / ÇSvH')}", "h": "", "ad": "", "y": ""})
                    ekle_not(y, f"Türkçe 3{G} programında bu gün hasta başı uygulaması yok; İngilizce programa göre gösteriliyor. "
                                "Teyit et.")
                ev.append(y)
            continue
        if k in ("ou", "pm"):
            baslik = OU if k == "ou" else PM
            alt = sorted({f"{a}{b}" for a, b in ALT.findall(up(x["t"]))})
            y = dict(x, t=baslik)
            if alt:
                y["g"] = alt
            gruplar = sorted({g[0] for g in (y.get("g") or [])} & set(buyuk)) if y.get("g") else buyuk
            if y.get("g") and not gruplar:
                continue   # yalnız İngilizce Tıp öğrencisi olmayan grupların satırı
            notlar = {}
            for G in gruplar:
                trs = tr_satir(G, x["d"], baslik)
                if not trs:
                    notlar[G] = (f"Türkçe 3{G} programında bu gün bu uygulama yok; İngilizce programa göre gösteriliyor. "
                                 "Teyit et.")
                elif not any((e["s"], e["e"]) == (x["s"], x["e"]) for e in trs):
                    notlar[G] = (f"Saat iki programda farklı yazılmış (İngilizce program: {_saat(x)}; Türkçe 3{G} programı: "
                                 f"{', '.join(_saat(e) for e in trs)}). Teyit et.")
                else:
                    notlar[G] = ""
            if len(set(notlar.values())) <= 1:
                n = next(iter(notlar.values()), "")
                if n:
                    ekle_not(y, n)
                ev.append(y)
            else:   # gruplara göre farklı not: grup grup ayrı satır
                for G, n in notlar.items():
                    z = dict(y, g=[a for a in (y.get("g") or [G]) if a[0] == G] or [G])
                    if n:
                        ekle_not(z, n)
                    ev.append(z)
            # alt gruba yazılmış ek oturum ('Öğretim üyesi Uygulama A1 Grubu - ALERJİ'): Türkçe tabloda o saatte o alt grubun
            # kaydı yoksa İngilizce programdaki satırdan uygulama kaydı
            if k == "ou" and alt:
                konu = re.sub(r"(?i)practice with clinical tutor|öğretim üyesi uygulama(sı)?|grubu?|group|\d+", " ",
                              ALT.sub(" ", x["t"]))
                konu = re.sub(r"[\s/\-–]+", " ", konu).strip()
                for a in alt:
                    if a not in tags:
                        continue
                    if any(u["g"] == [a] and u["d"] == x["d"] and _ortusur(u, x) for u in uy):
                        continue
                    uy.append({"d": x["d"], "s": x["s"], "e": x["e"], "n": tr_title(konu) if konu else "Öğretim üyesi uygulaması",
                               "hoca": "Öğretim üyesi uygulaması", "g": [a], "y": "", "dl": x.get("dl", ""),
                               "not": f"Ek oturum: İngilizce programda yalnız {', '.join(alt)} için yazılı; Türkçe uygulama "
                                      "tablosunda bu saatte yok. Teyit et."})
            continue
        if U.startswith("ELECTIVE"):
            x["k"] = "sec"
        elif re.search(r"\bEXAM", U):
            harf = [c for c in x["t"] if c.isalpha()]
            if harf and sum(c.isupper() for c in harf) >= 0.8 * len(harf) and not re.match(r"^\s*\d+\s*[-.)]", x["t"]):
                x["k"] = "exam"
        ev.append(x)
    for e in ev:
        for k in ("h", "ad", "y", "dl"):
            if not e.get(k):
                e.pop(k, None)

    # ---- amfi: İngilizce Tıp Dönem 3 satırları (bütün sınıf)
    week, am = amfi_rows(src["amfi"], 3, group_re=r"(?!)", warn=warn, dil="en")
    for a in am:
        a["g"] = None
    uy.sort(key=lambda u: (u["d"], u["s"] or "", u["g"][0], u["n"]))
    kullanilan = {x["kon"] for x in uy + ev if x.get("kon")}
    data = {"v": 1, "donem": 3, "en": True, "amfiWeek": week, "events": ev, "uyg": uy, "amfi": am,
            "kn": {k: v for k, v in tr.get("kn", {}).items() if k in kullanilan},
            "teyit": [{"g": buyuk, "t": "Uygulama grubun ve uygulama oturumların (hasta başı, öğretim üyesi uygulaması, patoloji/"
                                     "mikrobiyoloji) Türkçe Dönem 3 öğrenci listesinden ve uygulama tablolarından alındı. Bir "
                                     "uyuşmazlık görürsen dönem koordinatörlüğünden teyit et."}]}
    if "teyit:mp" in tags:
        data["teyit"].append({"g": ["teyit:mp"], "t": "Patoloji / mikrobiyoloji uygulama listesinde numaran yok. Hangi gruba "
                                                      "(A1, A2, B1, B2) yazıldığını dönem koordinatörlüğünden teyit et."})
        warn.append(f"{sum(1 for v in st.values() if 'teyit:mp' in v)} öğrenci patoloji/mikrobiyoloji listesinde yok")
    if "teyit:mpfark" in tags:
        data["teyit"].append({"g": ["teyit:mpfark"], "t": "Patoloji / mikrobiyoloji grubun Türkçe Tıp ve İngilizce Tıp listelerinde "
                                                          "farklı yazılmış; Türkçe Tıp listesine göre gösteriliyor. Teyit et."})
        warn.append("patoloji/mikrobiyoloji listelerinde farklı grup yazılan öğrenci var")
    dilim_duzelt(data)
    stats = {"students": len(st), "events": len(ev), "uyg": len(uy), "amfi": len(am),
             "hastabasi": sum(1 for e in ev if e["t"].startswith(HB)),
             "ogruye": sum(1 for u in uy if u.get("hoca") == "Öğretim üyesi uygulaması"),
             "mikpat": sum(1 for u in uy if u.get("ab"))}
    # İngilizce Dönem 3: ~100 öğrenci (A1–A4), ~1250 ders satırı, ~90 hasta başı günü, alt grup başına ~65 öğretim
    # üyesi uygulaması, ~20 patoloji/mikrobiyoloji oturumu
    need = {"students": 60, "events": 900, "hastabasi": 50, "ogruye": 150, "mikpat": 10}
    return data, st, stats, need, warn
