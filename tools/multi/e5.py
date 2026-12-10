"""İngilizce Tıp Dönem 5: A grubu (2'li A1/A2, 3'lü A1/A2/A3) — haftalık ders tablosu ('TIMETABLE'). Bkz. e45.py."""
from .e45 import build as _build


def build(src):
    data, st, stats, warn = _build(5, src)
    # İngilizce Dönem 5: ~83 öğrenci, A grubu, 2'li ve 3'lü alt gruplar
    need = {"students": 55, "events": 1000, "groups": 3}
    return data, st, stats, need, warn
