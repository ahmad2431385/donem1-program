"""İngilizce Tıp Dönem 4: A grubu (ikili A1/A2, dörtlü A1-1 …) — haftalık ders tablosu ('TIME TABLE'). Bkz. e45.py."""
from .e45 import build as _build


def build(src):
    data, st, stats, warn = _build(4, src)
    # İngilizce Dönem 4: ~67 öğrenci, yıl boyunca ~2000 ders satırı, A ve alt grupları
    need = {"students": 45, "events": 1000, "groups": 3}
    return data, st, stats, need, warn
