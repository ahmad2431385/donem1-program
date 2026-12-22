"""Dönem 2 Metabolizma PDÖ telafi listesi ("2026-2027 Dönem-2 Metabolizma-PDÖ Telafi").

Düzen: her grup (A1, A2) bir blok; başlık satırı (Grup · Numara · Ad · iki oturumun tarihi ve saati), altında öğrenciler;
oturum sütunlarında bütün blok için birleşik tek hücre: eğitici ve salon.

Listede Türkçe ve İngilizce Tıp öğrencileri, ayrıca üst dönem öğrencileri birlikte yazılıdır ve gruplar öğrencinin kendi
uygulama/PDÖ grubundan bağımsızdır (telafi A1 ≠ PDÖ a1). Bu yüzden ayrı etiket kullanılır ('pdotel:A1') ve oturum, öğrencinin
kayıtlı olduğu her dönemin programına yalnız o etiketle eklenir (build_all). Dönem 6'nın günlük programı olmadığı için eklenmez.
"""
import re

from .common import cell, clean, low, norm_no, parse_date, time_range, up
from .d2 import _pdo_hucre

ETIKET = "pdotel:"
AD = "PDÖ telafi"
KAYNAK = "Dönem 2 Metabolizma PDÖ telafi listesi"


def oku(sheets, warn):
    """-> ({grup: [{d, s, e, hoca, y}]}, {numara: [grup, …]}); numara hiçbir çıktıya yazılmaz"""
    gruplar, ogr = {}, {}
    for grid in sheets.values():
        cols, G = None, ""
        for i, r in enumerate(grid):
            if low(cell(r, 1)) in ("numara", "öğrenci no"):
                cols, G = [], ""
                for j in range(2, len(r)):
                    d, (s, e) = parse_date(cell(r, j)), time_range(cell(r, j))
                    if d and s and e:
                        cols.append((j, d.isoformat(), s, e))
                if not cols:
                    warn.append(f"PDÖ telafi satır {i + 1}: başlıkta tarih/saat okunamadı")
                continue
            if not cols:
                continue
            m = re.fullmatch(r"([A-H])\s*-?\s*([1-9])", up(cell(r, 0)))
            G = m.group(1) + m.group(2) if m else G
            no = norm_no(cell(r, 1))
            if not re.fullmatch(r"\d{10}", no or ""):
                continue
            if not G:
                warn.append(f"PDÖ telafi satır {i + 1}: grup adı okunamadı")
                continue
            if G not in ogr.setdefault(no, []):
                ogr[no].append(G)
            if G not in gruplar:
                gruplar[G] = []
                for sira, (j, d, s, e) in enumerate(cols):
                    hoca, y = _pdo_hucre(r[j] if j < len(r) else None, sira)
                    gruplar[G].append({"d": d, "s": s, "e": e, "hoca": hoca, "y": y})
    if not gruplar or not ogr:
        raise ValueError("PDÖ telafi listesinden grup ya da öğrenci okunamadı")
    return gruplar, ogr


def _dk(t):
    return int(t[:2]) * 60 + int(t[3:5])


def amfi_salonu(am, grup, x):
    """Haftalık amfi programında bu gruba ve saate yazılmış salon ('DÖNEM 2 PDÖ - A1 -14.00-15.50'); yoksa ''"""
    out = []
    for a in am:
        U = re.sub(r"D?[ÖO]NEM\s*-?\s*\d", " ", up(a["t"]))
        if a["d"] != x["d"] or "PDÖ" not in U or not re.search(rf"(?<![A-ZÇĞİÖŞÜ]){grup[0]}\s*-?\s*{grup[1]}(?!\d)", U):
            continue
        s, e = time_range(a["t"])
        s, e = (s, e) if s and e else (a["s"], a["e"])
        if s and e and max(_dk(s), _dk(x["s"])) < min(_dk(e), _dk(x["e"])) and a["r"] not in out:
            out.append(a["r"])
    return ", ".join(out)


def kayitlar(gruplar, am, donem):
    """Uygulama kayıtları (uyg biçiminde). donem: kaydın ekleneceği dönem (2, 3, "i2", "i4" …)"""
    out = []
    for g, ses in sorted(gruplar.items()):
        for x in ses:
            notlar = [f"Fakültenin {KAYNAK}nde {g} grubunda yazılısın."]
            salon = amfi_salonu(am, g, x)
            if salon and x["y"] and low(clean(salon)) != low(clean(x["y"])):
                notlar.append(f"Salon iki kaynakta farklı: haftalık amfi programında {salon}, telafi listesinde {x['y']}. "
                              "Gitmeden teyit et.")
            if str(donem)[-1] != "2":
                notlar.append("Bu bir Dönem 2 oturumudur; kendi döneminin dersiyle çakışıyorsa dönem koordinatörlüğünden teyit et.")
            out.append({"d": x["d"], "s": x["s"], "e": x["e"], "n": AD, "ttl": f"PDÖ telafi oturumu · {g} grubu", "hoca": x["hoca"],
                        "g": [ETIKET + g], "y": salon or x["y"], "dl": "Metabolizma Dilimi" if str(donem)[-1] == "2" else "", "not": " ".join(notlar), "tel": 1})
    return out


def ekle(data, st, telafi, am, donem):
    """Bu dönemin telafi listesindeki öğrencilerine etiketi, programa onların gruplarının oturumlarını ekler -> öğrenci sayısı"""
    gruplar, ogr = telafi
    hedef = {no: gs for no, gs in ogr.items() if no in st}
    for no, gs in hedef.items():
        st[no] = st[no] + [ETIKET + g for g in gs]
    var = {g for gs in hedef.values() for g in gs}
    if var:
        data["uyg"] = (data.get("uyg") or []) + kayitlar({g: s for g, s in gruplar.items() if g in var}, am, donem)
    return len(hedef)
