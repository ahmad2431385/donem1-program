"""Kaynak bekçisi (tools/kaynak_bekci.py): sayfa/klasör okuma ve karşılaştırma kuralları (ağ kullanmaz)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import kaynak_bekci as K  # noqa: E402

SAYFA = """<h2><button class="accordion-button">
                Ders Programı
              </button></h2><div><iframe src="https://drive.google.com/embeddedfolderview?id=1FOLDERxxxxxxxxxxxxxxxxxxx#list"></iframe></div>
<h2><button>Ölçme Ve Değerlendirme</button></h2><a href="https://cdn.istanbul.edu.tr/FileHandler2.ashx?f=donem-5-sinav-kurallari.docx">x</a>
<img src="https://cdn.istanbul.edu.tr/FileHandler2.ashx?f=logo.png">"""

KLASOR = """<div class="flip-entry" id="entry-1FILEaaaaaaaaaaaaaaaaaaaaa" tabindex="0"><div class="flip-entry-info">
<a href="https://drive.google.com/file/d/1FILEaaaaaaaaaaaaaaaaaaaaa/view?usp=drive_web" target="_blank"><div class="flip-entry-title">2026-2027 Dönem 1 Ders Programı</div></a></div></div>
<div class="flip-entry" id="entry-1SUBbbbbbbbbbbbbbbbbbbbbbb" tabindex="0"><div class="flip-entry-info">
<a href="https://drive.google.com/drive/folders/1SUBbbbbbbbbbbbbbbbbbbbbbb" target="_blank"><div class="flip-entry-title">Eski</div></a></div></div>"""


def test_sayfa_baglantilari():
    L = K.sayfa_baglantilari(SAYFA)
    assert ("1FOLDERxxxxxxxxxxxxxxxxxxx", "klasor", "Ders Programı") in L
    cdn = [x for x in L if x[1] == "cdn"]
    assert len(cdn) == 1 and cdn[0][0].endswith("donem-5-sinav-kurallari.docx") and cdn[0][2] == "Ölçme Ve Değerlendirme"


def test_klasor_listesi():
    assert K.klasor_listesi(KLASOR) == [("1FILEaaaaaaaaaaaaaaaaaaaaa", "dosya", "2026-2027 Dönem 1 Ders Programı"),
                                        ("1SUBbbbbbbbbbbbbbbbbbbbbbb", "klasor", "Eski")]


def _env(**k):
    return {i: {"ad": ad, "yer": yer, "kap": kap, "tur": "dosya"} for i, (ad, yer, kap) in k.items()}


def test_karsilastir():
    eski = _env(A=("Ders programı", "tr1: Ders Programı", "F1"), B=("Öğrenci listesi", "tr1: Ders Programı", "F1"),
                N=("Not", "tr1: Ders Notları", "F2"))
    okunan = {"A": "Dönem 1 · Ders programı", "B": "Dönem 1 · Öğrenci listesi"}
    # yeni dosya (program bölümünde) haber verilir; ders notları bölümündeki yeni dosya verilmez
    yeni = dict(eski, **_env(T=("PDÖ Telafi", "tr1: Ders Programı", "F1"), M=("Slayt", "tr1: Ders Notları", "F2")))
    r = K.karsilastir(eski, yeni, {"F1", "F2"}, okunan)
    assert [x["kimlik"] for x in r["yeni"]] == ["T"] and not r["kalkan"] and not r["eksik"]
    # okunan dosya kaldırıldı ve yerine yenisi kondu: eksik + kalkan + yeni
    yeni = {k: v for k, v in eski.items() if k != "A"}
    yeni.update(_env(A2=("Ders programı (yeni)", "tr1: Ders Programı", "F1")))
    r = K.karsilastir(eski, yeni, {"F1", "F2"}, okunan)
    assert [x["kimlik"] for x in r["eksik"]] == ["A"] and [x["kimlik"] for x in r["kalkan"]] == ["A"]
    assert r["kalkan"][0]["okunuyor"] == "Dönem 1 · Ders programı" and [x["kimlik"] for x in r["yeni"]] == ["A2"]
    # klasör bu sefer açılamadı: karar verilmez
    r = K.karsilastir(eski, {}, {"F2"}, okunan)
    assert not r["eksik"] and not r["kalkan"]
