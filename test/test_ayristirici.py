"""Derleyicilerin ortak okuyucuları için birim testleri (pytest).

Örnekler fakültenin kaynak dosyalarında gerçekten görülmüş yazımlardan alındı. Bir okuyucu değiştirilince bu testler
eski davranışın bozulmadığını gösterir. Çalıştırma: python3 -m pytest test/ -q
"""
import datetime as dt
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
from multi import common as c  # noqa: E402

D = dt.date


@pytest.mark.parametrize("girdi,beklenen", [
    ("7 Eylül 2026 Pazartesi", D(2026, 9, 7)),
    ("07.09.2026", D(2026, 9, 7)),
    ("23 Eylü 2026", D(2026, 9, 23)),            # kısaltılmış ay adı
    ("8 ARALIK 2026 SALI", D(2026, 12, 8)),
    ("  9 Aralik 2026", D(2026, 12, 9)),          # noktasız i
    ("12 ŞUBAT 2027 CUMA", D(2027, 2, 12)),
    ("2026-09-07", D(2026, 9, 7)),
    ("Pazartesi 7 Eylül", D(2026, 9, 7)),         # yılsız
    # kaynaklardaki yıl yazım hataları eğitim yılına yerleştirilir
    ("30 Kasım 2027", D(2026, 11, 30)),
    ("21 Mayıs 2026", D(2027, 5, 21)),
    ("1 Ocak 2026", D(2027, 1, 1)),
    (dt.datetime(2025, 12, 15), D(2026, 12, 15)),
    # geçersiz tarih: None (satır derleyicide uyarıyla atlanmalı)
    ("29 Şubat 2027", None),
    ("31.04.2027", None),
    ("", None),
    (None, None),
])
def test_parse_date(girdi, beklenen):
    assert c.parse_date(girdi) == beklenen


def test_egitim_yili_suresi():
    """Eğitim yılı koda sabit yazılı (2026–2027). Temmuz 2027'den sonra bu test bilerek başarısız olur:
    acad_year (tools/multi/common.py), build.py parse_date ve index.html TERM_START/TERM_END yeni yıla göre güncellenmeli."""
    assert c.acad_year(9) == 2026 and c.acad_year(3) == 2027
    assert dt.date.today() <= dt.date(2027, 7, 31), "Eğitim yılı sabitleri 2027–2028 için güncellenmeli"


@pytest.mark.parametrize("girdi,beklenen", [
    ("08.30 - 09.10", ("08:30", "09:10")),
    ("08:30-09:10", ("08:30", "09:10")),
    ("8.30-9.10", ("08:30", "09:10")),
    ("13.00 - 13.40 (07.09.2026)", ("13:00", "13:40")),   # hücrede tarih de yazılı
    ("08.30", (None, None)),
    ("08.30-", (None, None)),
    ("", (None, None)),
])
def test_time_range(girdi, beklenen):
    assert c.time_range(girdi) == beklenen


@pytest.mark.parametrize("girdi,beklenen", [
    ("UYGULAMA (A-B Grubu) - Histoloji", ["A", "B"]),
    ("A-B GRUBU", ["A", "B"]),
    ("(H Grubu)", ["H"]),
    ("(A, C GRUBU)", ["A", "C"]),
    ("(A/B GRUBU)", ["A", "B"]),
    ("E-F-G-H GRUBU PDÖ", ["E", "F", "G", "H"]),
    ("B grubu vitaminler", None),        # ders konusu, grup değil
    ("KAN-LENFOİD A GRUBU", None),       # tek harf, parantezsiz: sayılmaz
])
def test_mentioned_groups(girdi, beklenen):
    assert c.mentioned_groups(girdi) == beklenen


@pytest.mark.parametrize("girdi,beklenen", [
    (101999309, "0101999309"),           # Excel sayı olarak saklamış, baştaki 0 düşmüş
    (101999309.0, "0101999309"),
    ("0101999309", "0101999309"),
    ("101 999 309", "0101999309"),
    ("1234567", ""),
    ("010199930912", ""),
    (None, ""),
])
def test_norm_no(girdi, beklenen):
    assert c.norm_no(girdi) == beklenen


def _amfi(rows):
    return c.amfi_rows({"Hafta": rows}, 1)


def test_amfi_gun_bloklari_ve_grup():
    rows = [
        ["7 Aralık 2026 Pazartesi", "", ""],
        ["SAAT", "AZİZ SANCAR AMFİSİ", "KEMAL ATAY AMFİSİ"],
        ["08.30-09.10", "DÖNEM 1-TÜRKÇE - HÜCRE DİLİMİ", "DÖNEM 2-TÜRKÇE - A GRUBU"],
        ["09.20-10.00", "DÖNEM 1-TÜRKÇE - HÜCRE DİLİMİ", ""],
        ["8 Aralık 2026 Salı", "", ""],
        ["SAAT", "AZİZ SANCAR AMFİSİ", "KEMAL ATAY AMFİSİ"],
        ["08.30-09.10", "DÖNEM 1 - İ-1 GRUBU - DİKİŞ", "DÖNEM 1-İNGİLİZCE"],
        # sayfanın altında kalmış eski hafta kopyası okunmamalı
        ["1 Aralık 2026 Salı", "", ""],
        ["SAAT", "AZİZ SANCAR AMFİSİ", ""],
        ["08.30-09.10", "DÖNEM 1-TÜRKÇE - ESKİ", ""],
    ]
    week, out = _amfi(rows)
    assert week == "7–8 Aralık 2026"
    # ardışık aynı hücre tek kayıtta birleşir; İngilizce satırlar Türkçe programa girmez; eski hafta okunmaz
    assert out == [{"d": "2026-12-07", "s": "08:30", "e": "10:00", "r": "AZİZ SANCAR AMFİSİ",
                    "t": "DÖNEM 1-TÜRKÇE - HÜCRE DİLİMİ", "g": None}]
    week2, out2 = c.amfi_rows({"Hafta": rows}, 2)
    assert [x["g"] for x in out2] == [["A"]]
    _, en = c.amfi_rows({"Hafta": rows}, 1, dil="en")
    assert {x["t"] for x in en} == {"DÖNEM 1 - İ-1 GRUBU - DİKİŞ", "DÖNEM 1-İNGİLİZCE"}


def test_amfi_yazim_hatasi_onem():
    rows = [["7 Aralık 2026 Pazartesi"], ["SAAT", "AMFİ"], ["08.30-09.10", "ÖNEM 4 - İÇ HASTALIKLARI"]]
    _, out = c.amfi_rows({"Hafta": rows}, 4)
    assert len(out) == 1


def test_amfi_ikinci_sayfa_baska_hafta():
    ana = [["7 Aralık 2026 Pazartesi"], ["SAAT", "AMFİ"], ["08.30-09.10", "DÖNEM 1-TÜRKÇE - A"]]
    eski = [["15 Aralık 2025 / Pazartesi"], ["SAAT", "SALON"], ["08.30-09.10", "DÖNEM 1-TÜRKÇE - ESKİ"]]
    uyari = []
    _, out = c.amfi_rows({"Hafta": ana, "Sayfa4": eski}, 1, warn=uyari)
    assert [x["t"] for x in out] == ["DÖNEM 1-TÜRKÇE - A"]
    assert uyari and "bu haftanın değil" in uyari[0]


def test_pdo2_notu_turkce_ve_ingilizce():
    """Dönem 2 PDÖ listesinde olup Dönem 2 öğrenci listesinde olmayan üst dönem öğrencisi: etiket ve teyit notu."""
    from multi.eng import pdo2_notu
    for tr, grup, dil in ((True, "e3", "Numaran Dönem 2 PDÖ"), (False, "İ8", "Numaran İngilizce Tıp Dönem 2 PDÖ")):
        data, st = {}, {"0101000001": ["B", "B3"]}
        pdo2_notu(data, st, {"0101000001": [(grup, [("2026-12-09", "08:30", "10:20")])]}, tr=tr, bugun="2026-12-01")
        assert st["0101000001"][-1] == f"teyit:pdo2:{grup}"
        assert data["teyit"][0]["g"] == [f"teyit:pdo2:{grup}"]
        assert data["teyit"][0]["t"].startswith(dil) and "9 Aralık 2026 08:30–10:20" in data["teyit"][0]["t"]
        # aynı grup ikinci öğrencide: not bir kez yazılır
        st["0101000002"] = ["C"]
        pdo2_notu(data, st, {"0101000002": [(grup, [])]}, tr=tr)
        assert len(data["teyit"]) == 1 and st["0101000002"] == ["C", f"teyit:pdo2:{grup}"]


def test_pdo2_notu_gecmis_oturum():
    """Oturumların hepsi geçmişte kaldıysa not ve etiket yok; biri bugün ya da ileride ise var."""
    from multi.eng import pdo2_notu
    data, st = {}, {"0101000003": ["B"]}
    pdo2_notu(data, st, {"0101000003": [("b3", [("2026-12-03", "08:30", "10:20"), ("2026-12-04", "08:30", "10:20")])]}, tr=True, bugun="2026-12-10")
    assert not data.get("teyit") and st["0101000003"] == ["B"]
    pdo2_notu(data, st, {"0101000003": [("b3", [("2026-12-03", "08:30", "10:20"), ("2026-12-10", "08:30", "10:20")])]}, tr=True, bugun="2026-12-10")
    assert len(data["teyit"]) == 1 and st["0101000003"] == ["B", "teyit:pdo2:b3"]


def test_yalniz_pdo_listesindeki_numara_d2ye_eklenir():
    """Hiçbir öğrenci listesinde olmayan numara PDÖ grubuyla eklenir; başka dönemde kayıtlı olan eklenmez."""
    from multi.d2 import yalniz_pdo_ekle
    data, st = {}, {"0101000001": ["A", "a1"]}
    disi = {"0101000002": [("h4", [])], "0101000003": [("b3", [])]}
    assert yalniz_pdo_ekle(data, st, disi, lambda no: no == "0101000003") == 1
    assert st == {"0101000001": ["A", "a1"], "0101000002": ["H", "pdo:h4", "kismi"]}
    assert [t["g"] for t in data["teyit"]] == [["kismi"]]
    bos = {}
    assert yalniz_pdo_ekle(bos, st, {}, lambda no: False) == 0 and bos == {}


def test_baska_donemde():
    """Liste okunamazsa numara kayıtlı sayılır (ikinci dönem eklenmez); önceki yayında eklenmiş olan korunur."""
    from multi.build_all import baska_donemde

    class Kaynak:
        def __init__(self, bozuk=None):
            self.bozuk = bozuk

        def get(self, d, k, spec):
            if d == self.bozuk:
                raise RuntimeError("indirilemedi")
            return {"S": [["x", 101000004 if d == 4 else None]]}   # Excel'de baştaki 0 düşmüş

    d1 = {"sk": {"h0101000001": ["A"]}}
    onceki = {"sk": {"h0101000005": {"2": ["H", "pdo:h4", "kismi"]}}}
    k = baska_donemde(Kaynak(), d1, onceki, lambda no: "h" + no)
    assert k("0101000001") and k("0101000004") and not k("0101000005") and not k("0101000006")
    k = baska_donemde(Kaynak(5), d1, onceki, lambda no: "h" + no)
    assert k("0101000004") and k("0101000006") and not k("0101000005")


def test_d1_uygulama_yeri_alt_dizgiyle_karismaz():
    """17 Aralık 2026: "mikrobiyoloji" içindeki "biyoloji" Tıbbi Biyoloji salonuna eşleniyordu."""
    eski = sys.argv
    sys.argv = ["build.py"]   # build.py içe aktarılırken komut satırını okur
    try:
        import build
    finally:
        sys.argv = eski
    assert "Mikrobiyoloji Laboratuvarı – Kat 1" in build.place_for("Mikrobiyoloji")
    assert "Tıbbi Biyoloji Pratik Salonu" in build.place_for("Tıbbi Biyoloji")
    assert build.place_for("Temel Biyofizik") == "Temel Bilimler -1. kat"
    # her yer anahtarı yalnız kendi adına eşlenir; başka bir anahtarın içinde geçip onun yerini almaz
    for k, yer in build.PLACES:
        assert build.place_for(k) == yer or any(k2 != k and k2 in k for k2, _ in build.PLACES), k


def test_biyokimya_laboratuvari_2_katta():
    """24 Aralık 2026: fakültenin uygulama tablosundaki "3. kat" yanlış; laboratuvar 2. katta."""
    eski = sys.argv
    sys.argv = ["build.py"]
    try:
        import build
    finally:
        sys.argv = eski
    from multi import e1
    assert build.place_for("Tıbbi Biyokimya") == "Temel Bilimler 2. kat"
    Y = e1.yerler([["Biyokimya  : Temel Bilimler 3. kat "], ["Histoloji : Temel Bilimler -2. kat"]], [])
    assert e1.yer_bul("Tıbbi Biyokimya", Y)[1] == "Temel Bilimler 2. kat"
    assert e1.yer_bul("Histoloji", Y)[1] == "Temel Bilimler -2. kat"
