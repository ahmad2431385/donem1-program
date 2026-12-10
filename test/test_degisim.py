"""Değişim bekçisi (tools/multi/degisim.py): ani kayıpta yayın tutulur, olağan değişiklikte tutulmaz."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
from multi import degisim  # noqa: E402

GUN = "2026-12-10"


def veri(n=200, salon=True, hoca=True, gecmis=50):
    ev = [{"d": f"2026-12-{(i % 20) + 11:02d}", "s": f"{8 + i % 8:02d}:30", "t": f"Ders {i}", "y": "Aziz Sancar" if salon else "",
           "h": "Prof. Dr. X" if hoca else ""} for i in range(n)]
    ev += [{"d": "2026-11-02", "s": "08:30", "t": f"Eski {i}", "y": "Amfi"} for i in range(gecmis)]
    return {"events": ev, "uyg": [{"d": "2026-12-15", "s": "10:30", "n": f"U{i}", "g": ["A"]} for i in range(40)],
            "pdoGroups": {"a1": {"ses": [{"d": "2026-12-20", "s": "08:30"}, {"d": "2026-12-22", "s": "08:30"}]}},
            "rot": {"A1": [{"ad": "Staj", "b": "2026-12-01", "e": "2027-01-10"}] * 12}}


def test_ayni_veri_olagan():
    assert degisim.degerlendir(veri(), veri(), GUN)[0] is None


def test_gecmis_ve_eklenen_sayilmaz():
    yeni = veri(gecmis=0)                       # geçmiş dersler gitti (zaman geçti) → sorun değil
    yeni["events"] += [{"d": "2026-12-28", "s": "09:00", "t": "Yeni ders"}]
    assert degisim.degerlendir(veri(), yeni, GUN)[0] is None


def test_ders_kaybi_tutulur():
    s, ileti, _ = degisim.degerlendir(veri(200), veri(170), GUN)   # %15 gelecek ders kaybı
    assert s == "tut" and "gelecek ders 200 → 170" in ileti[0]


def test_kucuk_kayip_uyari():
    assert degisim.degerlendir(veri(200), veri(184), GUN)[0] == "uyar"       # %8, 16 ders
    assert degisim.degerlendir(veri(200), veri(197), GUN)[0] is None         # %1.5


def test_salon_ve_hoca_bosalmasi():
    assert degisim.degerlendir(veri(), veri(salon=False), GUN)[0] == "tut"
    assert degisim.degerlendir(veri(), veri(hoca=False), GUN)[0] == "tut"


def test_ogrenci_kaybi():
    assert degisim.degerlendir(veri(), veri(), GUN, ogrenci=(300, 250))[0] == "tut"
    assert degisim.degerlendir(veri(), veri(), GUN, ogrenci=(300, 299))[0] is None


def test_onay(monkeypatch):
    monkeypatch.setenv("DEGISIM_ONAY", "2, i3")
    assert degisim.onaylandi(2) and degisim.onaylandi("i3") and not degisim.onaylandi(1)
    monkeypatch.setenv("DEGISIM_ONAY", "hepsi")
    assert degisim.onaylandi("i6")
