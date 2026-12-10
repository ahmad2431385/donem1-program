#!/usr/bin/env python3
"""erisim.json'daki ayarları yayınlanacak siteye (_site) uygular.

- Site kapalıysa: _site yalnız bir "kapalı" sayfası ve simgelerden oluşur; program verileri hiç yüklenmez.
- Kapalı dönemler: o dönemlerin veri dosyaları yüklenmez (Dönem 1'de program içeriği boşaltılır);
  giriş ekranı o dönemin öğrencisine kapalı mesajını gösterir. Türkçe Tıp dönemleri sayı (4), İngilizce Tıp
  dönemleri "İ4" biçiminde yazılır; ingilizce_kapali: true bütün İngilizce Tıp dönemlerini kapatır.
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

    # 2) kapalı dönemler. Dönem anahtarları: "1".."6" Türkçe Tıp, "i1".."i6" İngilizce Tıp.
    #    erisim.json'da Türkçe dönemler sayı (ör. 4), İngilizce dönemler "İ4" biçiminde yazılır.
    def anahtar(x, alan):
        if isinstance(x, bool):
            hata(f"'{alan}' içinde geçersiz dönem: {x}")
        m = re.fullmatch(r"([iİI]?)\s*-?\s*([1-6])", str(x).strip())
        if not m:
            hata(f"'{alan}' içinde geçersiz dönem: '{x}'. Türkçe Tıp için sayı (ör. 4), İngilizce Tıp için \"İ4\" yazılır.")
        return ("i" if m.group(1) else "") + m.group(2)

    def liste(alan):
        v = A.get(alan) or []
        if not isinstance(v, list):
            hata(f"'{alan}' köşeli parantez içinde bir liste olmalı, ör. [4, 5] ya da [\"İ2\"]")
        return {anahtar(x, alan) for x in v}

    TR_D = {str(n) for n in range(1, 7)}
    EN_D = {"i" + k for k in TR_D}
    sira = lambda k: (k[0] == "i", int(k[-1]))
    etiket = lambda k: f"{k[1]} İngilizce" if k[0] == "i" else k

    donemler = liste("kapali_donemler")
    dk_bas, dk_bit = zaman(A.get("donem_kapali_baslangic"), "donem_kapali_baslangic"), zaman(A.get("donem_kapali_bitis"), "donem_kapali_bitis")
    if not aralikta(simdi, dk_bas, dk_bit):
        donemler = set()
    # "yalnız şu dönemler açık": listede olmayan bütün dönemler kapanır (tarih aralığından bağımsız)
    sadece_d = liste("sadece_acik_donemler")
    if sadece_d:
        donemler |= (TR_D | EN_D) - sadece_d
    # İngilizce Tıp bütünüyle kapalı (tarih aralığından bağımsız)
    if A.get("ingilizce_kapali") is True:
        donemler |= EN_D
    elif A.get("ingilizce_kapali") not in (None, False):
        hata("'ingilizce_kapali' true ya da false olmalı")
    # programı derlenmemiş (dosyası olmayan) İngilizce dönem açılmaz: öğrenci yarım bir sayfa görmez
    eksik = {k for k in EN_D - donemler if not os.path.exists(os.path.join(site, k + ".json"))}
    if eksik:
        print("Programı olmadığı için kapalı kalan İngilizce dönemler:", ", ".join(etiket(k) for k in sorted(eksik, key=sira)))
    donemler = sorted(donemler | eksik, key=sira)
    dmesaj = A.get("donem_kapali_mesaj") or "Dönem {donem} için Hemsefer şu an kapalıdır."

    ogr_p, d1_p = os.path.join(site, "ogr.json"), os.path.join(site, "data.json")
    ogr = json.load(open(ogr_p, encoding="utf-8")) if os.path.exists(ogr_p) else {"sk": {}}
    d1 = json.load(open(d1_p, encoding="utf-8"))
    kdf = ogr.get("kdf") or d1["kdf"]
    salt = bytes.fromhex(kdf["salt"])

    for d in donemler:
        if d == "1":   # data.json sayfanın açılışı için gerekli: yalnız program içeriği boşaltılır
            for k in ("events", "uyg", "amfi", "weekly", "secmeli", "changes"):
                if k in d1:
                    d1[k] = []
            d1["pdoGroups"] = {}
            d1["sk"] = {}
        else:
            p = os.path.join(site, (d if d[0] == "i" else "d" + d) + ".json")
            if os.path.exists(p):
                os.remove(p)
    if donemler:
        print("Kapalı dönemler:", ", ".join(etiket(k) for k in donemler))

    # Dönem 3 Türkçe öğrenci listesi İngilizce Tıp öğrencilerini de (A grubu) içerir. İngilizce Dönem 3 açıkken
    # bu öğrenciler yalnız İngilizce programı görür; kapalıyken eskisi gibi Türkçe 3A programını görür.
    if "i3" not in donemler:
        devir = 0
        for recs in (ogr.get("sk") or {}).values():
            if "i3" in recs and "3" in recs:
                del recs["3"]
                devir += 1
        if devir:
            print("İngilizce Dönem 3'e geçen öğrenci kaydı:", devir)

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

    # 4) onay sıfırlama: {numara: "YYYY-AA-GG SS:DD"} → {karma: ISO zaman}; bu zamandan önceki kullanım koşulları onayı geçersiz sayılır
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

    ogr["erisim"] = {"onaySifirla": sifirla, "kapaliDonemler": {d: dmesaj.replace("{donem}", etiket(d)) for d in donemler},
                     "engel": sorted(engel),
                     "engelMesaj": A.get("engelli_mesaj") or "Bu öğrenci numarası için Hemsefer'e erişim kapatılmıştır.",
                     "yalnizIzinli": bool(izinli),
                     "izinsizMesaj": A.get("izinsiz_mesaj") or "Hemsefer şu an yalnız belirli öğrencilere açıktır."}
    json.dump(ogr, open(ogr_p, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    json.dump(d1, open(d1_p, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print("Erişim ayarları uygulandı.")


if __name__ == "__main__":
    main()
