"""Öğrenci numaralarının tuzlu PBKDF2 karmalarını paralel hesaplar (her çekirdekte bir süreç)."""
import hashlib
import os
from concurrent.futures import ProcessPoolExecutor


def _one(args):
    no, salt, it = args
    return hashlib.pbkdf2_hmac("sha256", no.encode(), salt, it).hex()[:24]


def hash_many(nos, salt, it):
    """{numara: karma} döndürür; sonuç sıralı hesapla birebir aynıdır."""
    nos = sorted(set(nos))
    if len(nos) < 50:
        return {n: _one((n, salt, it)) for n in nos}
    with ProcessPoolExecutor(max_workers=os.cpu_count() or 2) as ex:
        return dict(zip(nos, ex.map(_one, [(n, salt, it) for n in nos], chunksize=32)))
