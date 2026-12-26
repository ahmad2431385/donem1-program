"""Tanıtım sayfası (tanitim/) ile uygulama (index.html) arasında kalması gereken bağlar."""
import json
import os
import re

KOK = os.path.join(os.path.dirname(__file__), "..")


def oku(yol):
    return open(os.path.join(KOK, yol), encoding="utf-8").read()


def test_bildirim_maddesi_iki_sayfada_ayni():
    """Koşullar ve gizlilik metnindeki bildirim formu maddesi iki yerde de aynı olmalı."""
    madde = [re.search(r'<li><a href="#bildir">Bildirim formuyla</a>.*?</li>', oku(p), re.S)[0] for p in ("index.html", "tanitim/index.html")]
    assert madde[0] == madde[1]


def test_tanitim_dosyalari_var():
    s = oku("tanitim/index.html")
    for f in set(re.findall(r'(?:src|data-src)="([\w/.-]+\.(?:webp|svg|jpg))(?:\?v=\w+)?"', s)) | {"paylasim.jpg", "giris.webp"}:
        assert os.path.exists(os.path.join(KOK, "tanitim", f)), f


def test_ornek_veride_kisi_bilgisi_yok():
    """Örnek program herkese açıktır: öğrenci numarası, öğrenci dizini ve öğretim üyesi adı içermemeli."""
    for f in os.listdir(os.path.join(KOK, "ornek")):
        s = oku("ornek/" + f)
        assert not re.search(r"\b(Prof|Doç|Dr|Uzm|Arş)\. ", s), f
        if f.endswith(".json"):
            assert "sk" not in json.loads(s), f
            assert not re.search(r"\b\d{10}\b", s), f
