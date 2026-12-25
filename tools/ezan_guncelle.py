#!/usr/bin/env python3
"""Diyanet İşleri Başkanlığı'nın İstanbul namaz vakitlerini okuyup ezan.json'a yazar.

Sayfada haftalık, aylık ve yıllık tablo vardır; hepsi okunur, aynı gün iki tabloda varsa vakitler aynı olmalıdır.
Sayfanın düzeni değişmişse ya da bir satır tutarsızsa hiçbir şey yazılmaz: ezan.json'ın önceki hâli kalır.

Kullanım: python3 tools/ezan_guncelle.py [--html dosya.html] [--out ezan.json]
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
import urllib.request
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

URL = "https://namazvakitleri.diyanet.gov.tr/tr-TR/9541/istanbul-icin-namaz-vakti"
BASLIK = ["Miladi Tarih", "Hicri Tarih", "İmsak", "Güneş", "Öğle", "İkindi", "Akşam", "Yatsı"]
AYLAR = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]
EN_AZ_ILERI = 20   # bugünden sonra en az bu kadar gün okunmalı


def metin(parca: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", parca))).strip()


def gun(yazi: str) -> date:
    m = re.fullmatch(r"(\d{1,2}) (\S+) (\d{4})(?: \S+)?", yazi)
    if not m or m[2] not in AYLAR:
        raise ValueError(f"tarih okunamadı: {yazi!r}")
    return date(int(m[3]), AYLAR.index(m[2]) + 1, int(m[1]))


def coz(sayfa: str) -> dict[str, list[str]]:
    """Sayfadaki tablolar → {"2026-12-26": [imsak, güneş, öğle, ikindi, akşam, yatsı, hicri tarih]}"""
    if "İstanbul Namaz Vakitleri" not in sayfa:
        raise ValueError("sayfa İstanbul'un namaz vakitleri sayfası değil")
    gunler: dict[str, list[str]] = {}
    for tablo in re.findall(r"<table.*?</table>", sayfa, re.S):
        satirlar = [[metin(h) for h in re.findall(r"<t[hd]\b.*?</t[hd]>", s, re.S)]
                    for s in re.findall(r"<tr.*?</tr>", tablo, re.S)]
        if not satirlar or satirlar[0] != BASLIK:
            continue
        for s in satirlar[1:]:
            if len(s) != 8:
                raise ValueError(f"satırda 8 sütun yok: {s}")
            vakit, hicri = s[2:], s[1]
            if not all(re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", v) for v in vakit) or vakit != sorted(set(vakit)):
                raise ValueError(f"vakitler sıralı değil: {s}")
            if not re.fullmatch(r"([1-9]|[12]\d|30) \S+( \S+)? 1[45]\d\d", hicri):
                raise ValueError(f"hicri tarih okunamadı: {s}")
            kayit, k = vakit + [hicri], gun(s[0]).isoformat()
            if gunler.setdefault(k, kayit) != kayit:
                raise ValueError(f"{k} iki tabloda farklı: {gunler[k]} / {kayit}")
    return gunler


def birlestir(eski: dict, yeni: dict, bugun: date) -> dict:
    """Yeni okunan günler geçerlidir; eskiden yalnız içinde bulunulan yıl ve sonrası korunur."""
    alt = f"{bugun.year}-01-01"
    hepsi = {**{k: v for k, v in eski.items() if k >= alt}, **yeni}
    for i in range(EN_AZ_ILERI + 1):
        k = (bugun + timedelta(days=i)).isoformat()
        if k not in hepsi:
            raise ValueError(f"{k} için vakit yok")
    return dict(sorted(hepsi.items()))


def main() -> int:
    a = argparse.ArgumentParser()
    a.add_argument("--html")
    a.add_argument("--out", default="ezan.json")
    a = a.parse_args()
    if a.html:
        sayfa = Path(a.html).read_text(encoding="utf-8")
    else:
        istek = urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0 (X11; Linux x86_64)", "Accept-Language": "tr"})
        with urllib.request.urlopen(istek, timeout=60) as r:
            sayfa = r.read().decode("utf-8")
    bugun = datetime.now(ZoneInfo("Europe/Istanbul")).date()
    out = Path(a.out)
    eski = json.loads(out.read_text(encoding="utf-8"))["gunler"] if out.exists() else {}
    try:
        yeni = coz(sayfa)
        if not all((bugun + timedelta(days=i)).isoformat() in yeni for i in range(EN_AZ_ILERI + 1)):
            raise ValueError(f"sayfada önümüzdeki {EN_AZ_ILERI} günün tamamı yok")
        hepsi = birlestir(eski, yeni, bugun)
    except ValueError as e:
        print(f"HATA: {e}; {out} değiştirilmedi.")
        return 1
    satir = ",\n".join(f"{json.dumps(k)}:{json.dumps(v, ensure_ascii=False, separators=(',', ':'))}" for k, v in hepsi.items())
    out.write_text(f'{{"surum":1,"yer":"İstanbul","kaynak":{json.dumps(URL)},"gunler":{{\n{satir}\n}}}}\n', encoding="utf-8")
    print(f"{len(yeni)} gün okundu; {out}: {len(hepsi)} gün ({min(hepsi)} – {max(hepsi)}).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
