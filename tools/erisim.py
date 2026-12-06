#!/usr/bin/env python3
"""erisim.json'daki ayarları yayınlanacak siteye (_site) uygular.

- Site kapalıysa: _site yalnız bir "kapalı" sayfası ve simgelerden oluşur; program verileri hiç yüklenmez.
- Kapalı dönemler: o dönemlerin veri dosyaları yüklenmez (Dönem 1'de program içeriği boşaltılır);
  giriş ekranı o dönemin öğrencisine kapalı mesajını gösterir.
- Engelli numaralar: giriş listesinden çıkarılır; giriş ekranı engel mesajını gösterir. Siteye numara değil,
  yalnız tuzlu karması gider.
Ayar dosyası bozuksa hata verir ve yayın yapılmaz (sitede önceki hâli kalır).
Kullanım: python3 tools/erisim.py erisim.json _site
"""
import datetime as dt
import hashlib
import html
import json
import os
import re
import shutil
import sys

TZ = dt.timezone(dt.timedelta(hours=3))   # İstanbul (yaz saati yok)


def hata(msg):
    print("HATA (erisim.json): " + msg)
    sys.exit(3)


def zaman(s, ad):
    s = (s or "").strip()
    if not s:
        return None
    m = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})(?:[ T](\d{1,2}):(\d{2}))?", s)
    if not m:
        hata(f"'{ad}' tarihi anlaşılamadı: '{s}'. Örnek: 2027-01-15 09:00")
    y, mo, d, h, mi = m.groups()
    try:
        return dt.datetime(int(y), int(mo), int(d), int(h or 0), int(mi or 0), tzinfo=TZ)
    except ValueError:
        hata(f"'{ad}' geçersiz bir tarih: '{s}'")


def aralikta(simdi, bas, bit):
    """Tarih verilmemişse kapatma süresizdir; yalnız başlangıç: o andan itibaren; yalnız bitiş: o ana kadar."""
    return (bas is None or simdi >= bas) and (bit is None or simdi < bit)


def kapali_sayfa(mesaj):
    m = html.escape(mesaj)
    return f"""<!DOCTYPE html>
<html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Hemsefer · kapalı</title><meta name="theme-color" content="#0b6b55"><meta name="robots" content="noindex">
<link rel="icon" href="icon.svg" type="image/svg+xml"><link rel="apple-touch-icon" href="icon-180.png"><link rel="manifest" href="manifest.json">
<style>
:root{{--bg:#f3f5f4;--card:#fff;--ink:#12211c;--muted:#5d6d67;--line:#dfe6e3;--accent:#0b6b55}}
@media (prefers-color-scheme:dark){{:root{{--bg:#0e1412;--card:#151d1a;--ink:#e6efeb;--muted:#9aaba4;--line:#26322e;--accent:#4cc9a4}}}}
*{{box-sizing:border-box}}body{{margin:0;min-height:100vh;display:grid;place-items:center;background:var(--bg);color:var(--ink);
font:16px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;padding:24px 16px}}
.k{{max-width:440px;width:100%;background:var(--card);border:1px solid var(--line);border-radius:18px;padding:28px 24px;text-align:center}}
img{{width:72px;height:72px;border-radius:18px}}h1{{margin:14px 0 4px;font-size:24px}}small{{color:var(--muted);letter-spacing:.05em;text-transform:uppercase;font-weight:600;font-size:12px}}
p{{margin:14px 0 0;color:var(--muted)}}
</style></head><body><main class="k"><img src="icon.svg" alt=""><div><small>İstanbul Tıp</small></div><h1>Hemsefer</h1><p>{m}</p></main></body></html>
"""


def main():
    ayar_p, site = sys.argv[1], sys.argv[2]
    if not os.path.exists(ayar_p):
        print("erisim.json yok: kısıtlama uygulanmadı.")
        return
    try:
        A = json.load(open(ayar_p, encoding="utf-8"))
    except json.JSONDecodeError as e:
        hata(f"dosya bozuk (satır {e.lineno}, sütun {e.colno}): {e.msg}. Virgül, tırnak ve köşeli parantezleri kontrol et.")
    simdi = dt.datetime.now(TZ)
    print("İstanbul saati:", simdi.strftime("%Y-%m-%d %H:%M"))

    # 1) site tamamen kapalı mı?
    sk_bas, sk_bit = zaman(A.get("site_kapali_baslangic"), "site_kapali_baslangic"), zaman(A.get("site_kapali_bitis"), "site_kapali_bitis")
    # site_kapali true ise kapanır; tarih yazılmışsa yalnız o aralıkta kapalıdır
    kapali = A.get("site_kapali") is True and aralikta(simdi, sk_bas, sk_bit)
    if kapali:
        keep = {"icon.svg", "icon-180.png", "icon-512.png", "icon-maskable-512.png", "manifest.json"}
        for f in os.listdir(site):
            p = os.path.join(site, f)
            if f not in keep:
                shutil.rmtree(p) if os.path.isdir(p) else os.remove(p)
        mesaj = A.get("site_kapali_mesaj") or "Hemsefer şu an kapalıdır."
        open(os.path.join(site, "index.html"), "w", encoding="utf-8").write(kapali_sayfa(mesaj))
        print("SİTE KAPALI: yalnız kapalı sayfası yayınlanıyor.")
        return

    # 2) kapalı dönemler
    try:
        donemler = sorted({int(x) for x in (A.get("kapali_donemler") or [])})
    except (TypeError, ValueError):
        hata("'kapali_donemler' yalnız sayılardan oluşmalı, ör. [4, 5]")
    if any(d < 1 or d > 6 for d in donemler):
        hata("'kapali_donemler' 1 ile 6 arasında olmalı")
    dk_bas, dk_bit = zaman(A.get("donem_kapali_baslangic"), "donem_kapali_baslangic"), zaman(A.get("donem_kapali_bitis"), "donem_kapali_bitis")
    if not aralikta(simdi, dk_bas, dk_bit):
        donemler = []
    # "yalnız şu dönemler açık": listede olmayan bütün dönemler kapanır (tarih aralığından bağımsız)
    try:
        sadece_d = sorted({int(x) for x in (A.get("sadece_acik_donemler") or [])})
    except (TypeError, ValueError):
        hata("'sadece_acik_donemler' yalnız sayılardan oluşmalı, ör. [4, 5]")
    if any(d < 1 or d > 6 for d in sadece_d):
        hata("'sadece_acik_donemler' 1 ile 6 arasında olmalı")
    if sadece_d:
        donemler = sorted(set(donemler) | ({1, 2, 3, 4, 5, 6} - set(sadece_d)))
    dmesaj = A.get("donem_kapali_mesaj") or "Dönem {donem} için Hemsefer şu an kapalıdır."

    ogr_p, d1_p = os.path.join(site, "ogr.json"), os.path.join(site, "data.json")
    ogr = json.load(open(ogr_p, encoding="utf-8")) if os.path.exists(ogr_p) else {"sk": {}}
    d1 = json.load(open(d1_p, encoding="utf-8"))
    kdf = ogr.get("kdf") or d1["kdf"]
    salt = bytes.fromhex(kdf["salt"])

    for d in donemler:
        if d == 1:   # data.json sayfanın açılışı için gerekli: yalnız program içeriği boşaltılır
            for k in ("events", "uyg", "amfi", "weekly", "secmeli", "changes"):
                if k in d1:
                    d1[k] = []
            d1["pdoGroups"] = {}
            d1["sk"] = {}
        else:
            p = os.path.join(site, f"d{d}.json")
            if os.path.exists(p):
                os.remove(p)
    if donemler:
        print("Kapalı dönemler:", ", ".join(map(str, donemler)))

    # 3) engelli numaralar ve "yalnız şu numaralar açık" (numara ya da hazır 24 haneli karma)
    def karmalar(alan):
        out = set()
        for x in A.get(alan) or []:
            x = str(x).strip()
            if re.fullmatch(r"[0-9a-f]{24}", x):
                out.add(x)
                continue
            no = re.sub(r"\D", "", x)
            if 8 <= len(no) < 10:
                no = no.zfill(10)
            if len(no) < 8:
                hata(f"'{alan}' içinde geçersiz numara: '{x}'")
            out.add(hashlib.pbkdf2_hmac("sha256", no.encode(), salt, kdf["iter"]).hex()[:24])
        return out
    engel, izinli = karmalar("engelli_numaralar"), karmalar("sadece_acik_numaralar")
    for h in engel:
        ogr.get("sk", {}).pop(h, None)
        (d1.get("sk") or {}).pop(h, None)
    if engel:
        print("Engelli numara sayısı:", len(engel))
    if izinli:   # listede olmayan herkes giriş dizininden çıkar (engelli listesi her zaman önceliklidir)
        for sk in (ogr.get("sk", {}), d1.get("sk") or {}):
            for h in [h for h in sk if h not in izinli]:
                sk.pop(h)
        print("Yalnız izinli numaralar açık:", len(izinli))

    # 4) onay sıfırlama: {numara: "YYYY-AA-GG SS:DD"} → {karma: ISO zaman}; bu zamandan önceki yasal uyarı onayı geçersiz sayılır
    sifirla = {}
    oz = A.get("onay_sifirla") or {}
    if not isinstance(oz, dict):
        hata("'onay_sifirla' {\"numara\": \"YYYY-AA-GG SS:DD\"} biçiminde olmalı")
    for no, z in oz.items():
        no = re.sub(r"\D", "", str(no))
        if 8 <= len(no) < 10:
            no = no.zfill(10)
        if len(no) < 8:
            hata(f"'onay_sifirla' içinde geçersiz numara: '{no}'")
        t = zaman(z, "onay_sifirla")
        if t is None:
            hata(f"'onay_sifirla' içinde {no} için tarih yazılmalı")
        sifirla[hashlib.pbkdf2_hmac("sha256", no.encode(), salt, kdf["iter"]).hex()[:24]] = t.isoformat()
    if sifirla:
        print("Onayı sıfırlanan numara sayısı:", len(sifirla))

    ogr["erisim"] = {"onaySifirla": sifirla, "kapaliDonemler": {str(d): dmesaj.replace("{donem}", str(d)) for d in donemler},
                     "engel": sorted(engel),
                     "engelMesaj": A.get("engelli_mesaj") or "Bu öğrenci numarası için Hemsefer'e erişim kapatılmıştır.",
                     "yalnizIzinli": bool(izinli),
                     "izinsizMesaj": A.get("izinsiz_mesaj") or "Hemsefer şu an yalnız belirli öğrencilere açıktır."}
    json.dump(ogr, open(ogr_p, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    json.dump(d1, open(d1_p, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print("Erişim ayarları uygulandı.")


if __name__ == "__main__":
    main()
