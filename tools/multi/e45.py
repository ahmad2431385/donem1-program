"""İngilizce Tıp Dönem 4 ve 5: tek grup (A) ve alt grupları; haftalık ders tablosu tek sayfada ('TIME TABLE' /
'TIMETABLE'). Düzen Türkçe Dönem 4–5 tablolarıyla aynı (d45.weekly), yalnız başlıklar İngilizce:
'N. Week' / 'N. WEEK' satırı (tarihler), 'TIME' satırı ya da ikinci 'N. WEEK' satırı (gün adları: Monday …),
saat satırları (1. sütun saat, 2. sütun alt grup: A, A1, A2-1 …), bölüm başlıkları ('INTERNAL MEDICINE SECTION').

Kaynakta yalnız düzen dolgusu olan ifadeler sayfanın (Türkçe) diline çevrilir, ders adları kaynaktaki gibi kalır:
'LUNCH BREAK' -> 'ÖĞLE ARASI', 'FREE TIME' -> 'SERBEST ÇALIŞMA', 'EXAM WEEK' -> 'SINAV HAFTASI',
'MAKE-UP EXAM WEEK' -> 'BÜTÜNLEME SINAV HAFTASI', 'HALF-TERM HOLIDAY' / 'SEMESTER BREAK' -> 'YARIYIL TATİLİ',
'NEW YEAR BREAK' -> 'YILBAŞI TATİLİ', 'FREE TIME (…)' -> 'SERBEST ÇALIŞMA (…)'.
Böylece sayfanın öğle arası, serbest saat, sınav haftası ve tatil kuralları İngilizce programda da aynen çalışır.
"""
import datetime as dt
import json
import re

from . import d45
from .common import clean, up, norm_no, amfi_rows, en_title, KaynakHatasi

GUN = re.compile(r"^(MONDAY|TUESDAY|WEDNESDAY|THURSDAY|FRIDAY|SATURDAY|SUNDAY|PAZARTES[İI]|SALI|ÇARŞAMBA|PERŞEMBE|CUMA)$")   # .upper() ile
DOLGU = [
    (re.compile(r"^MAKE[\s-]*UP\s+EXAMS?\s+WEEK$"), "BÜTÜNLEME SINAV HAFTASI"),
    (re.compile(r"^EXAMS?\s+WEEK$"), "SINAV HAFTASI"),
    (re.compile(r"^LUNCH(\s+BREAK)?$"), "ÖĞLE ARASI"),
    (re.compile(r"^(FREE\s+TIME|FREE\s+STUDY|SELF[\s-]*STUDY|STUDY\s+TIME)$"), "SERBEST ÇALIŞMA"),
    (re.compile(r"^(HALF[\s-]*TERM\s+(HOLIDAY|BREAK)|SEMESTER\s+(BREAK|HOLIDAY)|MID[\s-]*TERM\s+BREAK)$"), "YARIYIL TATİLİ"),
    (re.compile(r"^NEW\s+YEAR('?S)?(\s+DAY)?\s+(HOLIDAY|BREAK)$"), "YILBAŞI TATİLİ"),
]
# 'FREE TIME (YEAR 3)', 'FREE TIME (Dönem 2 sınav)': serbest saat, parantezdeki açıklama kalır
SERBEST_ONEK = re.compile(r"^FREE\s+TIME\s*(\(.*\))\s*$", re.I)
# uygulama satırı: 'CLINICAL PRACTICE', 'DERMATOLOGY / CLINICAL PRACTISE' (up() i harfini İ yapar)
UYG = r"^(?!.*(EXAM|SINAV)).*(PRACT[Iİ]|UYGULAMA)"


def dolgu(v):
    """yalnız dolgu ifadesi olan hücre Türkçe karşılığıyla; diğerleri olduğu gibi"""
    if not isinstance(v, str):
        return v
    u = clean(v).upper()
    for rx, tr in DOLGU:
        if rx.match(u):
            return tr
    m = SERBEST_ONEK.match(clean(v))
    if m:
        return "SERBEST ÇALIŞMA " + m.group(1)
    return v


def _saat(v):
    """'09:00:00' / time(9, 0) -> '09:00' (tek saat yazılmış satır, ör. sınav saati); aralıksa None"""
    if isinstance(v, dt.time):
        return f"{v.hour:02d}:{v.minute:02d}"
    if isinstance(v, dt.datetime):
        return f"{v.hour:02d}:{v.minute:02d}"
    m = re.fullmatch(r"\s*(\d{1,2})[:.](\d{2})(?::\d{2})?\s*", str(v or ""))
    return f"{int(m.group(1)):02d}:{m.group(2)}" if m else None


def hazirla(grid):
    """İngilizce tabloyu d45.weekly'nin okuduğu düzene getirir (kaynak satırları değişmez; kopya üzerinde çalışır)."""
    out = []
    for i, r in enumerate(grid):
        r = list(r or [])
        if not r:
            out.append(r)
            continue
        a = clean(r[0]) if r[0] is not None else ""
        # İngilizce metinde up() kullanılmaz: Türkçe kural i harfini İ yapar ("Friday" -> "FRİDAY")
        gunler = [clean(x).upper() for x in r[2:7] if x is not None and clean(x)]
        if gunler and all(GUN.match(g) for g in gunler):
            continue   # gün adları satırı ('TIME | | Monday …' ya da ikinci '1. WEEK | GROUP | Monday …')
        m = re.match(r"^(\d+)\s*\.\s*(WEEK|HAFTA)", a.upper())
        if m:
            r[0] = f"{m.group(1)}. HAFTA"
            if len(r) > 1 and r[1] is not None and re.match(r"^(\d+\s*\.\s*WEEK|PRACTICE GROUP|GROUP)$", clean(r[1]).upper()):
                r[1] = None
        elif a.upper() in ("TIME", "SAAT"):
            r[0] = "SAAT"
        else:
            tek = _saat(r[0]) if r[0] is not None and not re.search(r"\d\s*-\s*\d", str(r[0])) else None
            if tek:   # tek saat yazılmış satır: bir sonraki saat satırının başına kadar (yoksa 50 dk)
                son = None
                for r2 in grid[i + 1:i + 4]:
                    if r2 and r2[0] is not None:
                        x = re.match(r"\s*(\d{1,2})[:.](\d{2})", str(r2[0]) if not isinstance(r2[0], dt.time) else f"{r2[0].hour}:{r2[0].minute:02d}")
                        if x:
                            son = f"{int(x.group(1)):02d}:{x.group(2)}"
                            break
                if not son or son <= tek:
                    t = int(tek[:2]) * 60 + int(tek[3:]) + 50
                    son = f"{t // 60:02d}:{t % 60:02d}"
                r[0] = f"{tek}-{son}"
        r = [r[0], r[1] if len(r) > 1 else None] + [dolgu(x) for x in r[2:]]
        out.append(r)
    return out


def bolum_adi(t):
    """'INTERNAL MEDICINE SECTION' -> 'Internal Medicine Section'"""
    return en_title(t)


def program(sheets, donem, warn):
    """ders tablosunun sayfası: 'TIME TABLE' / 'TIMETABLE' (rotasyon sayfası değil)"""
    ad = next((n for n in sheets if re.sub(r"\s+", "", up(n)) == "TIMETABLE"), None)
    if ad is None:
        raise KaynakHatasi("ders", "ders tablosu sayfası ('TIME TABLE') bulunamadı")
    ev = d45.weekly(hazirla(sheets[ad]), "A", donem, warn, ad, baslik=bolum_adi, uyg=UYG)
    for e in ev:
        # "… BİTİRME SINAVI SAAT: 10.30" satırı tabloda 10:00 saatinde: metindeki saat ile satırın saati farklı
        m = re.search(r"\bSAAT\s*:?\s*(\d{1,2})[.:](\d{2})", up(e.get("t", "")))
        if m and e.get("s") and f"{int(m.group(1)):02d}:{m.group(2)}" != e["s"]:
            x = f"{int(m.group(1)):02d}:{m.group(2)}"
            t = (f"Programda bu satır {e['s']} saatinde, metninde ise saat {x} yazıyor; sınav listesinde {x} gösteriliyor. "
                 "Saatini dönem koordinatörlüğünden teyit et.")
            if t not in (e.get("not") or ""):
                e["not"] = (e["not"] + " " + t) if e.get("not") else t
        if e.get("k"):
            continue
        t = up(e.get("t", ""))
        # Türkçe Tıp'taki "SEÇMELİ STAJ" satırı gibi seçmeli staj olarak gösterilir
        if re.match(r"ELECTIVE\b", t):
            e["k"] = "sec"
        # İngilizce programdaki "GÖZ HASTALIKLARI SÖZLÜ 13:00" gibi satırlar ("SINAV" sözcüğü yok) sınavdır
        elif re.search(r"\bSÖZLÜ\b", t):
            e["k"] = "exam"
    return ev, ad


def students4(sheets):
    """Tekli grup · ikili grup · dörtlü grup · numara (Türkçe Dönem 4 listesiyle aynı sütunlar)"""
    return d45.students4(sheets)


def students5(sheets, warn):
    """2'li grup · 3'lü grup · numara · ad (Türkçe listeden farklı: ana grup sütunu yok, hepsi A grubu)"""
    out = {}
    for grid in sheets.values():
        for r in grid:
            if len(r) < 3:
                continue
            no = norm_no(r[2])
            g2 = up(clean(r[0])).replace(" ", "") if r[0] is not None else ""
            g3 = up(clean(r[1])).replace(" ", "") if r[1] is not None else ""
            if not no or not re.fullmatch(r"A[12]", g2):
                continue
            if g3 and not re.fullmatch(r"A[123]", g3):
                warn.append(f"listede tanınmayan 3'lü grup '{g3}'")
                g3 = ""
            if no in out and out[no] != ["A", "2:" + g2] + (["3:" + g3] if g3 else []):
                raise KaynakHatasi("ogrenci", "bir numara listede iki farklı gruba yazılmış")
            out[no] = ["A", "2:" + g2] + (["3:" + g3] if g3 else [])
    return out


def rotasyon_eslesme(sheets):
    """Dönem 5 rotasyon sayfası ('Rotasyon İng'): üst başlık satırlarında hangi 3'lü grubun hangi 2'li grupla birlikte
    döndüğü yazar (A-1 | A-2 | A-2 / A-1 | A-2 | A-3): {'A3': 'A2', …}. Okunamazsa None."""
    ad = next((n for n in sheets if "ROTASYON" in up(n) or "ROTATION" in up(n)), None)
    if ad is None:
        return None
    satirlar = []
    for r in sheets[ad][:8]:
        v = [up(clean(x)).replace(" ", "").replace("-", "") if x is not None else "" for x in r[4:10]]
        if v and all(re.fullmatch(r"A[123]?", x) for x in v if x) and any(v):
            satirlar.append(v)
    if len(satirlar) < 3:
        return None
    iki, uc = satirlar[1], satirlar[2]
    es = {}
    for a, b in zip(uc, iki):
        if re.fullmatch(r"A[123]", a or "") and re.fullmatch(r"A[12]", b or ""):
            es[a] = b
    return es or None


def amfi_etiket(am, roster):
    """İngilizce amfi satırının kime ait olduğu: açık alt grup ('A1 GRUBU', 'A 2 GRUBU') listede varsa o, grup yazmayan
    İngilizce satır bütün sınıfın (A). Dönem 5'te 'A 2 GRUBU' ikili mi üçlü mü belli değilse kimseye bağlanmaz."""
    for a in am:
        T = up(a["t"])
        m = re.search(r"(?<![A-ZÇĞİÖŞÜ])A\s*-?\s*(\d)?(?:\s*-\s*(\d))?\s*GRUBU", T)
        if m and m.group(1):
            tag = "A" + m.group(1) + (f"-{m.group(2)}" if m.group(2) else "")
            cands = [t for t in (tag, "2:" + tag, "3:" + tag) if t in roster]
            a["lg"] = cands if len(cands) == 1 else ["-"]
        else:
            a["lg"] = ["A"]
        a["g"] = None


def build(donem, src):
    warn = []
    ev, sayfa = program(src["ders"], donem, warn)
    st = students4(src["ogrenci"]) if donem == 4 else students5(src["ogrenci"], warn)
    roster = {t for v in st.values() for t in v}
    week, am = amfi_rows(src["amfi"], donem, warn=warn, dil="en")
    amfi_etiket(am, roster)
    teyit = []
    if donem == 5:
        teyit = teyit5(src["ders"], ev, st, warn)
    for e in ev:
        for k in ("h", "ad", "y", "dl"):
            if not e.get(k):
                e.pop(k, None)
    seen, uniq = set(), []
    for e in ev:
        k = json.dumps(e, sort_keys=True, ensure_ascii=False)
        if k not in seen:
            seen.add(k)
            uniq.append(e)
    ev = uniq
    # kaynakta olup listede olmayan alt grup etiketleri (yazım hatası): kimseye gösterilmeyeceği için uyarılır
    bilinmeyen = sorted({g for e in ev for g in e["g"] if g not in roster and g != "*"})
    if bilinmeyen:
        warn.append("programda öğrenci listesinde olmayan grup etiketleri: " + ", ".join(bilinmeyen[:12]))
    data = {"v": 1, "donem": donem, "en": True, "amfiWeek": week, "events": ev, "uyg": [], "amfi": am}
    if teyit:
        data["teyit"] = teyit
    stats = {"students": len(st), "events": len(ev), "amfi": len(am),
             "groups": len({g for e in ev for g in e["g"] if re.fullmatch(r"(\d:)?A\d?(-\d)?", g)})}
    return data, st, stats, warn


def teyit5(sheets, ev, st, warn):
    """Dönem 5: öğrenci listesindeki 2'li grup, rotasyon tablosunun eşleşmesinden farklıysa (ör. listede 2'li A1 ama
    3'lü A2; rotasyon tablosunda 3'lü A2, 2'li A2 ile döner) haftalık programın 2'li grup yazdığı haftalarda o öğrenciye
    not düşülür: program listedeki 2'li gruba göre gösterilir, öğrenci teyit eder (kullanıcının kararı)."""
    es = rotasyon_eslesme(sheets)
    if not es:
        warn.append("rotasyon tablosunun grup eşleşmesi okunamadı; 2'li/3'lü grup tutarlılığı denetlenemedi")
        return []
    celiskili = {no for no, t in st.items()
                 if any(x.startswith("3:") for x in t) and any(x.startswith("2:") for x in t)
                 and es.get(next(x for x in t if x.startswith("3:"))[2:]) not in (None, next(x for x in t if x.startswith("2:"))[2:])}
    if not celiskili:
        return []
    for no in celiskili:
        st[no] = st[no] + ["teyit:2li"]
    # 2'li grup yazan haftalar (pazartesi)
    hafta = sorted({(dt.date.fromisoformat(e["d"]) - dt.timedelta(days=dt.date.fromisoformat(e["d"]).weekday())).isoformat()
                    for e in ev if any(g.startswith("2:") for g in e["g"])})
    # ardışık haftaları aralıklara topla
    araliklar = []
    for h in hafta:
        b = dt.date.fromisoformat(h)
        if araliklar and (b - dt.date.fromisoformat(araliklar[-1][1])).days <= 3:
            araliklar[-1][1] = (b + dt.timedelta(days=4)).isoformat()
        else:
            araliklar.append([h, (b + dt.timedelta(days=4)).isoformat()])
    warn.append(f"{len(celiskili)} öğrencinin 2'li grubu rotasyon tablosundaki eşleşmeyle uyuşmuyor; o haftalarda teyit notu gösterilecek")
    return [{"g": ["teyit:2li"], "b": b, "e": e, "eg": "2:",
             "t": "Öğrenci listesindeki 2'li grubun ile rotasyon tablosundaki grup eşleşmen farklı görünüyor. "
                  "Bu hafta program öğrenci listesindeki 2'li grubuna göre gösteriliyor; hangi staja gideceğini dönem koordinatörlüğünden teyit et."}
            for b, e in araliklar]
