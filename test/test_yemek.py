"""Yemek menüsü okuyucusu: ay sonunda SKS'de az gün kalınca güncelleme durmamalı, eksik okuma yine yakalanmalı."""
import sys
from datetime import date
from pathlib import Path

import pytest

pytest.importorskip("playwright")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
from yemek_guncelle import en_az_gun, menu_guncel  # noqa: E402


@pytest.mark.parametrize("bugun, beklenen", [
    (date(2026, 12, 1), 5), (date(2026, 12, 25), 5),
    (date(2026, 12, 26), 4),   # Cumartesi: 28-31 Aralık kaldı
    (date(2026, 12, 31), 1), (date(2027, 1, 31), 0),   # Pazar: iş günü kalmadı
    (date(2027, 10, 28), 1), (date(2027, 10, 29), 0),   # 29 Ekim Cuma tatil
])
def test_ay_sonu(bugun, beklenen):
    assert en_az_gun(bugun.year, bugun.month, bugun) == beklenen


def test_baska_ay():
    assert en_az_gun(2027, 1, date(2026, 12, 31)) == 5


def test_tatilde_sonraki_gunler_yeter():
    """1 Ocak 2027: SKS bugünü atlayıp 4 Ocak'tan başlıyor; güncelleme durmamalı."""
    assert menu_guncel(["2027-01-04", "2027-01-05"], date(2027, 1, 1))
    assert menu_guncel(["2027-01-04"], date(2027, 1, 4))


def test_eski_liste_yakalanir():
    assert not menu_guncel(["2027-01-04", "2027-01-05"], date(2027, 1, 6))
    assert not menu_guncel([], date(2027, 1, 1))
