"""İngilizce Tıp Dönem 6 (intörnlük): Türkçe Dönem 6 ile aynı düzendeki rotasyon tablosu ('TIMETABLE' sayfası) ve
öğrenci listesi (tekli grup · 2'li grup · 4'lü grup · sıra · numara · ad). Staj adları kaynaktaki gibi İngilizce kalır.

Türkçe Dönem 6'dan farkı: 4 dörtlü grup (A1-1A, A1-1B, A1-2A, A1-2B), tatil "SEMESTER BREAK", sınıf daha küçük
(eşikler buna göre). Sayfada not girişi ve sınav yok (Türkçe Dönem 6 ile aynı).
"""
import re

from . import d6
from .common import clean, up, en_title, tr_title

YER = re.compile(r"AMFİ|AMFI|SALON|DERSLİK|HASTANE|KAMPÜS|BİNA|HALL|AMPHI|CLASSROOM|HOSPITAL|BUILDING|CAMPUS")


def staj_adi(raw):
    """'BECOME A PHYSICIAN, WELCOME TO MEDICINE (AZİZ SANCAR AMFİSİ)' -> ('Become a Physician, Welcome to Medicine', 'Aziz Sancar Amfisi')
    'PUPLIC HEALTH AND PREVENTIVE MEDICANE (Theoretical Course)' -> ('Puplic Health and Preventive Medicane (theoretical course)', '')"""
    t = clean(raw)
    yer = ""
    m = re.search(r"\(([^)]*)\)\s*$", t)
    if m and YER.search(up(m.group(1))):
        yer = tr_title(m.group(1)) if any(c in "ÇĞİÖŞÜçğıöşü" for c in m.group(1)) else en_title(m.group(1))
        t = t[:m.start()].strip()
    ek = ""
    m = re.search(r"\(([^)]*)\)\s*$", t)
    if m:
        ek = " (" + clean(m.group(1)).lower() + ")"
        t = t[:m.start()].strip()
    return en_title(t) + ek, yer


def build(src):
    warn = []
    rows, weeks, duyuru = d6.rotations(src["rot"], warn, beklenen=4)
    rot = {sub: d6.staj_list(ws, adlandir=staj_adi, tatil=r"BREAK|HOLIDAY|TATİL") for sub, ws in sorted(rows.items())}
    st = d6.students(src["ogrenci"], warn)
    nweeks = len(weeks)
    for sub, ws in rows.items():
        bos = [w for w, b, e, v in ws if not v]
        if bos:
            warn.append(f"{sub}: {len(bos)} haftada staj yazılmamış (hafta {', '.join(map(str, bos[:6]))})")
        if len(ws) != nweeks:
            raise d6.KaynakHatasi("rot", f"{sub}: {len(ws)} hafta (tabloda {nweeks})")
    eksik = sorted({t[-1] for t in st.values()} - set(rot))
    if eksik:
        raise d6.KaynakHatasi("rot", "öğrenci listesindeki gruplar rotasyon tablosunda yok: " + ", ".join(eksik))
    wk = sorted(weeks.values())
    data = {"v": 1, "donem": 6, "en": True, "events": [], "uyg": [], "amfi": [], "rot": rot,
            "duyuru": [d6.duyuru_item(t) for t in duyuru],
            "yil": {"b": wk[0][0].isoformat(), "e": wk[-1][1].isoformat()} if wk else None}
    stats = {"students": len(st), "groups": len(rot), "weeks": nweeks,
             "staj": sum(len(v) for v in rot.values()), "kullanilan": len({t[-1] for t in st.values()})}
    # İngilizce Dönem 6: 78 öğrenci, 4 dörtlü grup, 50 hafta (2026–2027)
    need = {"students": 60, "groups": 4, "weeks": 40, "kullanilan": 4}
    return data, st, stats, need, warn
