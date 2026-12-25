"""Ezan vakitleri: Diyanet sayfasını okuyan araç (tools/ezan_guncelle.py) ve depodaki ezan.json."""
import json
import os
import sys
from datetime import date, timedelta

import pytest

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(KOK, "tools"))
import ezan_guncelle as eg  # noqa: E402

V = ["06:48", "08:21", "13:09", "15:28", "17:48", "19:15"]


def sayfa(*satirlar):
    s = lambda h, e: "<tr>" + "".join(f"<{e} class='x'> {x} </{e}>" for x in h) + "</tr>"  # noqa: E731
    return "<title>İstanbul Namaz Vakitleri</title><table>" + s(eg.BASLIK, "th") + "".join(s(x, "td") for x in satirlar) + "</table>"


def test_tablo_okunur():
    assert eg.coz(sayfa(["26 Aralık 2026 Cumartesi", "17 Recep 1448", *V])) == {"2026-12-26": V + ["17 Recep 1448"]}


@pytest.mark.parametrize("satir", [
    ["26 Aralık 2026 Cumartesi", "17 Recep 1448", *V[:5], "9:15"],
    ["26 Aralık 2026 Cumartesi", "17 Recep 1448", V[1], V[0], *V[2:]],
    ["26 Foo 2026 Cumartesi", "17 Recep 1448", *V],
    ["26 Aralık 2026 Cumartesi", "", *V],
])
def test_bozuk_satir_reddedilir(satir):
    with pytest.raises(ValueError):
        eg.coz(sayfa(satir))


def test_iki_tablo_uyusmazsa_reddedilir():
    with pytest.raises(ValueError):
        eg.coz(sayfa(["26 Aralık 2026 Cumartesi", "17 Recep 1448", *V], ["26 Aralık 2026 Cumartesi", "17 Recep 1448", *V[:5], "19:16"]))


def test_birlestirme_gelecegi_korur_eski_yili_atar():
    b = date(2027, 1, 5)
    eski = {(date(2026, 12, 20) + timedelta(days=i)).isoformat(): ["eski"] for i in range(60)}
    h = eg.birlestir(eski, {"2027-01-06": ["yeni"]}, b)
    assert min(h) == "2027-01-01" and h["2027-01-06"] == ["yeni"] and h["2027-02-10"] == ["eski"]
    with pytest.raises(ValueError):
        eg.birlestir({}, {"2027-01-06": ["yeni"]}, b)


def test_depodaki_vakitler_kesintisiz():
    g = json.load(open(os.path.join(KOK, "ezan.json"), encoding="utf-8"))["gunler"]
    gunler = [date.fromisoformat(k) for k in g]
    assert all(b - a == timedelta(days=1) for a, b in zip(gunler, gunler[1:]))
    assert all(len(v) == 7 and v[:6] == sorted(v[:6]) for v in g.values())
