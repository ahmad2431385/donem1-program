"""Yemek menüsü okuyucusu: ay sonunda SKS'de az gün kalınca güncelleme durmamalı, eksik okuma yine yakalanmalı."""
import sys
from datetime import date
from pathlib import Path

import pytest

pytest.importorskip("playwright")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
from yemek_guncelle import en_az_gun  # noqa: E402


@pytest.mark.parametrize("bugun, beklenen", [
    (date(2026, 12, 1), 5), (date(2026, 12, 25), 5),
    (date(2026, 12, 26), 4),   # Cumartesi: 28-31 Aralık kaldı
    (date(2026, 12, 31), 1), (date(2027, 1, 31), 1),
])
def test_ay_sonu(bugun, beklenen):
    assert en_az_gun(bugun.year, bugun.month, bugun) == beklenen


def test_baska_ay():
    assert en_az_gun(2027, 1, date(2026, 12, 31)) == 5
