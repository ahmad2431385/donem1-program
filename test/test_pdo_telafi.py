"""Dönem 2 PDÖ telafi listesi (tools/multi/pdo_telafi.py): okuma, salon, dönemlere ekleme. Numaralar uydurmadır."""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
from multi import pdo_telafi as pt  # noqa: E402

BAS = ["Grup", "Numara", "Ad", "25 Aralık 2026 \nCuma\n14.00-15.50", "28 Aralık 2026 Pazartesi\n10.30-12.20"]
H1 = "\n\nArş. Gör. Dr. Örnek KİŞİ\n\nHulusi Behçet Kütüphanesi Salon 2\n \n"
H2 = ("\nDr. Öğr. Üyesi Örnek KİŞİ\n\n1. Oturum: Hulusi Behçet Kütüphanesi \nSalon 3\n"
      "2. Oturum: Hulusi Behçet Kütüphanesi \nSalon 1\n ")
LISTE = {"Sayfa1": [BAS, ["A1", "0101000001", "X", H1, H1], ["A1", "0101000002", "X", H1, H1],
                    BAS, ["A2", "0102000003", "X", H2, H2]]}
AM = [{"d": "2026-12-25", "s": "13:30", "e": "16:20", "r": "Sim Salon 2", "t": "DÖNEM 2 PDÖ - A1 -14.00-15.50", "g": None},
      {"d": "2026-12-25", "s": "13:30", "e": "16:20", "r": "Sim Salon 3", "t": "DÖNEM 2 PDÖ- A2--14.00-15.50", "g": None}]


def test_liste_okunur():
    uyari = []
    g, ogr = pt.oku(LISTE, uyari)
    assert not uyari
    assert ogr == {"0101000001": ["A1"], "0101000002": ["A1"], "0102000003": ["A2"]}
    assert [(x["d"], x["s"], x["e"], x["y"]) for x in g["A1"]] == [
        ("2026-12-25", "14:00", "15:50", "Hulusi Behçet Kütüphanesi Salon 2"), ("2026-12-28", "10:30", "12:20", "Hulusi Behçet Kütüphanesi Salon 2")]
    # oturum oturum yazılan salonda alt satırdaki 'Salon 3' kaybolmaz
    assert [x["y"] for x in g["A2"]] == ["Hulusi Behçet Kütüphanesi Salon 3", "Hulusi Behçet Kütüphanesi Salon 1"]
    assert g["A2"][0]["hoca"] == "Dr. Öğr. Üyesi Örnek KİŞİ"


def test_bos_liste_hata_verir():
    with pytest.raises(ValueError):
        pt.oku({"S": [["başka", "düzen"]]}, [])


def test_yalniz_listedekilere_eklenir():
    t = pt.oku(LISTE, [])
    data, st = {"uyg": []}, {"0101000001": ["H", "h2", "pdo:d4"], "0101000009": ["A", "a1", "pdo:a1"]}
    assert pt.ekle(data, st, t, AM, 2) == 1
    assert st == {"0101000001": ["H", "h2", "pdo:d4", "pdotel:A1"], "0101000009": ["A", "a1", "pdo:a1"]}
    assert {tuple(u["g"]) for u in data["uyg"]} == {("pdotel:A1",)} and len(data["uyg"]) == 2
    ilk, son = data["uyg"]
    # amfi programındaki salon esas alınır, listedeki farklı salon notta yazılır; amfi programı henüz çıkmamış günde listedeki salon
    assert ilk["y"] == "Sim Salon 2" and "Hulusi Behçet Kütüphanesi Salon 2" in ilk["not"]
    assert son["y"] == "Hulusi Behçet Kütüphanesi Salon 2" and "farklı" not in son["not"]
    # listede öğrencisi olmayan döneme hiçbir şey eklenmez
    bos = {}
    assert pt.ekle(bos, {"0101000009": ["A"]}, t, AM, 5) == 0 and not bos
    # üst dönem: çakışma notu
    ust, s3 = {}, {"0102000003": ["A", "A1"]}
    assert pt.ekle(ust, s3, t, AM, "i4") == 1 and "Dönem 2 oturumudur" in ust["uyg"][0]["not"]
