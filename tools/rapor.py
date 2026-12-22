"""Otomatik güncelleme bildirimi: hangi dönemin hangi dosyası hatasız indirilip işlenemedi ya da siteye yansımadı.

İş akışının sonunda çalışır; adımların günlüklerinden ve raporlarından sorunları dönem ve dosya adıyla toplar,
depoda bir "sorun" (GitHub issue) açar ve depo sahibini anar. GitHub bu yüzden depo sahibine e-posta atar.

E-posta ne zaman gelir (aynı sorun her saat e-posta yağdırmasın diye):
  - sorun ilk kez görülünce (sorun açılır),
  - sorunların listesi değişince (yeni dosya bozuldu ya da biri düzeldi),
  - sorun sürdükçe günde bir kez hatırlatma,
  - bütün dosyalar yeniden hatasız işlenip site güncellenince ("giderildi", sorun kapanır).
Yarım saatlik hızlı kontrolde indirilemeyen dosya bildirilmez: karar saat başındaki tam güncellemeye bırakılır,
orada da indirilemezse bildirilir.

Kullanım (iş akışında): python3 tools/rapor.py --out out          (ortam: STEPS, MOD, DEVAM, KURALLAR, GITHUB_*)
Deneme:                 python3 tools/rapor.py --out out --deneme (örnek bir bildirim açar ve kapatır)
Yerelde önizleme:       python3 tools/rapor.py --out out --yazdir (GitHub'a bir şey göndermez)
"""
import argparse
import datetime as dt
import hashlib
import json
import os
import re
import sys
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from multi.build_all import TUM, AMFI, OPTIONAL, ad as donem_adi  # noqa: E402

TZ = dt.timezone(dt.timedelta(hours=3))
ISARET = "<!-- hemsefer-guncelleme -->"
BASLIK = "Hemsefer otomatik güncelleme sorunu"

# Dönem 1 dosyaları (tools/fetch.sh) ve bütün dönemlerin dosyalarının okunur adları (sitedeki "Asıl programlarım" adlarıyla)
D1 = {"ders": ("Ders programı", "1FcXgJIn7L9oFJKFCGLrSeefXHocrToAe", "xlsx"),
      "uyg": ("Uygulama tablosu", "1fdYXS38zxnWCoWYsFDca3bPHa0PXzKJV", "xlsx"),
      "ogrenci": ("Öğrenci listesi", "1oT06DD-PRquePt2iPr-DhSwjMWX5hb_l", "xlsx"),
      "pdo": ("PDÖ programı (Yaşamın Moleküler Temelleri)", "1i7xq3uRfMV_bgHqYH7MH3KKuIxLug3ki", "xlsx"),
      "secmeli": ("Seçmeli ders amfi listesi", "1QeZqtxNLkRj1pViCGyP6_rWbFp61PulE", "xlsx")}
ADLAR = {
    (0, "amfi"): "Haftalık amfi programı",
    (2, "ogrenci"): "Öğrenci listesi", (2, "ders"): "Ders programı", (2, "uyg"): "Uygulama tablosu",
    (2, "dikey"): "Dikey Koridor 2 uygulama takvimi",
    (2, "pdo"): "Metabolizma PDÖ listesi", (2, "pdo_telafi"): "Metabolizma PDÖ telafi listesi",
    (3, "ogrenci"): "Öğrenci listesi", (3, "ders_A"): "3A ders programı", (3, "ders_B"): "3B ders programı",
    (3, "hastabasi_A"): "Hasta başı · A grubu", (3, "hastabasi_B"): "Hasta başı · B grubu",
    (3, "mikpat_liste"): "Mikrobiyoloji-patoloji öğrenci listesi", (3, "mikpat_prog"): "Mikrobiyoloji-patoloji uygulama programı",
    (3, "ogruye_A"): "Öğretim üyesi uygulaması · A grubu", (3, "ogruye_B"): "Öğretim üyesi uygulaması · B grubu",
    (4, "ogrenci"): "Öğrenci listesi", (4, "ders"): "Rotasyon tablosu ve ders programları",
    (5, "ogrenci"): "Öğrenci listesi", (5, "ders"): "Ders programı",
    (6, "ogrenci"): "Öğrenci listesi", (6, "rot"): "Rotasyon tablosu",
    # İngilizce Tıp (İngilizce Dönem 3'ün Türkçe Dönem 3'ten gelen dosyaları dosya() içinde adlandırılır)
    ("i1", "ogrenci"): "Öğrenci listesi", ("i1", "ders"): "Ders programı", ("i1", "uyg"): "Uygulama tablosu (Medical skills)",
    ("i1", "pdo"): "PDÖ programı",
    ("i2", "ogrenci"): "Öğrenci listesi", ("i2", "ders"): "Ders programı", ("i2", "uyg"): "Uygulama tablosu", ("i2", "pdo"): "PDÖ programı",
    ("i3", "ders"): "Ders programı", ("i3", "mikpat_liste_en"): "Mikrobiyoloji-patoloji öğrenci listesi (İngilizce)",
    ("i4", "ogrenci"): "Öğrenci listesi", ("i4", "ders"): "Rotasyon tablosu ve ders programları",
    ("i5", "ogrenci"): "Öğrenci listesi", ("i5", "ders"): "Ders programı",
    ("i6", "ogrenci"): "Öğrenci listesi", ("i6", "rot"): "Rotasyon tablosu",
}
# kontrolde eksik çıkan sayı hangi dosyadan gelir
SAYI_DOSYA = {
    1: {"students": ["ogrenci"], "sk": ["ogrenci"], "events": ["ders"], "uyg": ["uyg"], "secmeli": ["secmeli"]},
    2: {"students": ["ogrenci"], "events": ["ders"], "uyg": ["uyg"]},
    3: {"students": ["ogrenci"], "events": ["ders_A", "ders_B"], "ogruye": ["ogruye_A", "ogruye_B"],
        "mikpat": ["mikpat_liste"], "hastabasi": ["hastabasi_A", "hastabasi_B"]},
    4: {"students": ["ogrenci"], "events": ["ders"], "groups": ["ders"]},
    5: {"students": ["ogrenci"], "events": ["ders"], "groups": ["ders"]},
    6: {"students": ["ogrenci"], "groups": ["rot"], "weeks": ["rot"], "kullanilan": ["ogrenci", "rot"]},
    "i1": {"students": ["ogrenci"], "events": ["ders"], "tablo": ["uyg"], "groups": ["ogrenci"]},
    "i2": {"students": ["ogrenci"], "events": ["ders"], "uyg": ["uyg"], "groups": ["ogrenci"]},
    "i3": {"students": ["ogrenci"], "events": ["ders"], "hastabasi": ["hastabasi_A", "hastabasi_B"], "ogruye": ["ogruye_A", "ogruye_B"],
           "mikpat": ["mikpat_prog"]},
    "i4": {"students": ["ogrenci"], "events": ["ders"], "groups": ["ders"]},
    "i5": {"students": ["ogrenci"], "events": ["ders"], "groups": ["ders"]},
    "i6": {"students": ["ogrenci"], "groups": ["rot"], "weeks": ["rot"], "kullanilan": ["ogrenci", "rot"]},
}
SAYI_AD = {"students": "öğrenci", "sk": "öğrenci kaydı", "events": "ders satırı", "uyg": "uygulama", "secmeli": "seçmeli ders",
           "ogruye": "öğretim üyesi uygulaması", "mikpat": "mikro-pato listesindeki öğrenci", "hastabasi": "hasta başı oturumu",
           "groups": "grup", "weeks": "hafta", "kullanilan": "öğrenci listesinde kullanılan grup", "tablo": "uygulama tablosu satırı"}
# Dönem 1 derleyicisinde (tools/build.py) hangi işlev hangi dosyayı okur
D1_ISLEV = {"students": "ogrenci", "ders": "ders", "uygulama": "uyg", "amfi": "amfi", "pdo": "pdo", "secmeli": "secmeli"}


IN = {1: "'in", 2: "'nin", 3: "'ün", 4: "'ün", 5: "'in", 6: "'nın"}   # Dönem 2'nin, 3'ün …


def dad(n):
    """okunur dönem adı: 3 -> Dönem 3, "i3" -> İngilizce Tıp Dönem 3"""
    return donem_adi(n)


def dek(n):
    """ek: Dönem 3'ün, İngilizce Tıp Dönem 3'ün"""
    return IN[int(str(n)[-1])]


def dsira(d):
    """sıralama: Türkçe dönemler, İngilizce dönemler, en sonda bütün dönemler (0)"""
    return (d == 0, isinstance(d, str), int(str(d)[-1]) if d else 0)


def hata_tr(e):
    """Sık görülen İngilizce hata iletileri Türkçe"""
    e = re.sub(r"^(RuntimeError|KaynakHatasi): ", "", e or "")
    for a, b in [(r"File is not a zip file|BadZipFile.*", "Excel/Word dosyası değil; Drive erişimi kapanmış ya da dosya değiştirilmiş olabilir"),
                 (r"HTTP Error 404.*", "dosya bulunamadı (404); silinmiş ya da taşınmış olabilir"),
                 (r"HTTP Error 403.*", "erişim reddedildi (403); paylaşım ayarı değişmiş olabilir"),
                 (r"HTTP Error 5\d\d.*", "Google sunucusu yanıt vermedi"),
                 (r"(timed out|TimeoutError).*", "zaman aşımı; Google yanıt vermedi"),
                 (r"\S+ beklenen dosya değil \(Drive erişimi\?\)", "Excel/Word dosyası gelmedi; Drive erişimi kapanmış ya da dosya değiştirilmiş olabilir")]:
        e = re.sub(a, b, e)
    return e


def link(kind, fid):
    if kind == "sheet":
        return f"https://docs.google.com/spreadsheets/d/{fid}"
    if kind == "doc":
        return f"https://docs.google.com/document/d/{fid}"
    if kind == "url":
        return fid
    return f"https://drive.google.com/file/d/{fid}/view"


def dosya(donem, key):
    """(dönem, anahtar) -> (okunur ad, bağlantı)"""
    if key == "amfi":
        return ADLAR[(0, "amfi")], link(*AMFI)
    if donem == 1:
        ad, fid, kind = D1[key]
        return ad, link(kind, fid)
    spec = TUM.get(donem, {}).get(key)
    a = ADLAR.get((donem, key)) or (ADLAR[(3, key)] + " (Türkçe Dönem 3 dosyası)" if donem == "i3" and (3, key) in ADLAR else key)
    return a, (link(*spec) if spec else "")


def oku(p):
    try:
        return open(p, encoding="utf-8").read()
    except OSError:
        return None


def jsonoku(p):
    try:
        return json.load(open(p, encoding="utf-8"))
    except (OSError, ValueError):
        return None


# değişim bekçisinin tuttuğu yayını onaylama yolu (multi/degisim.py)
ONAY_NOTU = ("Kaynakta gerçekten böyle bir değişiklik olduysa (ör. fakülte haftayı programdan çıkardıysa): GitHub'da Actions → "
             "\"Program verisini güncelle\" → Run workflow → \"değişimi onayla\" alanına {n} yazıp çalıştırın; değişiklik yayınlanır.")


def degisim_uyarilari(out):
    """Yayınlanan ama dikkat çekici değişiklikler (bekçinin 'uyar' seviyesi ya da onaylanmış 'tut'): [(dönem adı, ileti)]"""
    L = []
    m = re.search(r"^DEĞİŞİM BEKÇİSİ(?: uyarı|: onaylandı, yayınlanıyor): (.*)$", oku(os.path.join(out, "d1_update.log")) or "", re.M)
    if m:
        L.append(("Dönem 1", m.group(1)))
    for r in (jsonoku(os.path.join(out, "rapor_multi.json")) or {}).get("donemler", []):
        if r.get("degisim") and not r.get("degisim_tut"):
            L.append((dad(r["donem"]), "; ".join(r["degisim"])))
    return L


def kaynak_link(k):
    return k if k.startswith("http") else f"https://drive.google.com/file/d/{k}/view"


def kaynak_bekci(out):
    """Kaynak bekçisinin son raporu: bu çalışmada tarandıysa out/, yoksa depodaki son tarama (3 saatte bir taranır)."""
    return jsonoku(os.path.join(out, "kaynak_bekci.json")) or \
        jsonoku(os.path.join(os.path.dirname(os.path.abspath(__file__)), "kaynak_bekci_durum.json")) or {}


def topla(out, steps, mod, devam, kurallar):
    """-> sorun listesi: {anahtar, donem (0 = bütün dönemler), dosya, link, sorun, etki}"""
    S = []

    def ekle(donem, key, sorun, etki, ad=None, url=None):
        a, u = dosya(donem, key) if key else (ad, url)
        # anahtar: dönem + dosya + sorunun türü (hata metni saatten saate değişse de aynı sorun sayılır)
        S.append({"anahtar": f"{donem}:{key or ad}:{re.split(r'[(:]', sorun)[0].strip()[:40]}", "donem": donem, "dosya": ad or a, "link": url or u,
                  "sorun": sorun, "etki": etki})

    tam = devam == "1"
    # beklenmedik adım hataları (adım hiç çalışamadı ya da çöktü)
    ADIM = {"cekme": "Depo indirilemedi", "python": "Python kurulamadı", "bagimlilik": "Bağımlılıklar kurulamadı",
            "kaynak": "Kaynakları indirme adımı çöktü", "d1": "Dönem 1 adımı çöktü", "multi": "Dönem 2–6 ve İngilizce Tıp adımı çöktü",
            "watch": "Sınav kuralları adımı çöktü", "araclar": None, "kur": None}
    for sid, ad in ADIM.items():
        if ad and (steps.get(sid) or {}).get("outcome") == "failure":
            ekle(0, None, f"{ad}; güncelleme yarıda kaldı.", "Bu güncellemedeki değişiklikler siteye yansımadı.", ad="Güncelleme iş akışı", url="")
    if not tam:
        return S   # hızlı kontrol: indirilemeyen dosyalar saat başındaki tam güncellemede bildirilir

    # Dönem 1: indirme (tools/fetch.sh)
    flog = oku(os.path.join(out, "d1_fetch.log")) or ""
    fcode = (oku(os.path.join(out, "d1_fetch.code")) or "0").strip()
    d1_etki = "Dönem 1 güncellenmedi; sitedeki Dönem 1 programı önceki hâliyle kalıyor."
    amfi_sorun = None
    for m in re.finditer(r"^HATA: indirilemedi: \S*?([a-z_]+)\.(xlsx|json)\s*$", flog, re.M):
        k = m.group(1)
        if k == "amfi":
            amfi_sorun = "İndirilemedi (Google E-Tablo açılamadı ya da boş geldi)."
        elif k in D1:
            ekle(1, k, "İndirilemedi (Drive dosyası açılamadı ya da Excel dosyası gelmedi).", d1_etki)
    for m in re.finditer(r"^uyarı: (pdo|secmeli)\.xlsx indirilemedi", flog, re.M):
        k = m.group(1)
        ekle(1, k, "İndirilemedi.", "Dönem 1'in geri kalanı güncellendi; " + ("PDÖ grupları önceki hâliyle kullanılıyor." if k == "pdo" else
                                                                            "seçmeli ders listesi (Dönem 1–3) önceki hâliyle kullanılıyor."))
    if fcode != "0" and not any(x["donem"] == 1 for x in S) and not amfi_sorun:
        ekle(1, None, "Dönem 1 kaynakları indirilemedi (hangi dosya olduğu günlükte yazmıyor).", d1_etki, ad="Dönem 1 kaynakları", url="")

    # Dönem 1: derleme ve kontrol (tools/update.sh)
    ulog = oku(os.path.join(out, "d1_update.log")) or ""
    d1code = (steps.get("d1") or {}).get("outputs", {}).get("code", "0")
    m = re.search(r"^uyarı: seçmeli sayısı (\d+), secmeli\.xlsx olmadan", ulog, re.M)
    if m:
        ekle(1, "secmeli", f"Okunamadı: dosyadan yalnız {m.group(1)} ders çıktı (en az 20 beklenir).",
             "Dönem 1'in geri kalanı güncellendi; seçmeli ders listesi (Dönem 1–3) önceki hâliyle kullanılıyor.")
    if fcode == "0" and d1code not in ("0", ""):
        m = re.search(r"KONTROL BAŞARISIZ, yayın yapılmayacak: (.*)$", ulog, re.M)
        tut = re.search(r"^DEĞİŞİM BEKÇİSİ: yayın tutuldu: (.*)$", ulog, re.M)
        if tut:
            ekle(1, None, f"Programda ani ve büyük bir kayıp görüldü: {tut.group(1)[:300]}.", d1_etki + " " + ONAY_NOTU.format(n="1"),
                 ad="Dönem 1 (değişim bekçisi)", url="")
        elif m:
            for part in m.group(1).split("; "):
                mm = re.match(r"(\w+)=(\S+) \(en az (\d+)\)", part)
                if not mm:
                    continue
                for k in SAYI_DOSYA[1].get(mm.group(1), []):
                    ekle(1, k, f"Kontrolden geçemedi: {mm.group(2)} {SAYI_AD.get(mm.group(1), mm.group(1))} okundu (en az {mm.group(3)} beklenir). "
                               "Dosyanın düzeni değişmiş olabilir.", d1_etki)
        else:
            fn = [f for f in re.findall(r'File "[^"]*build\.py", line \d+, in (\w+)', ulog) if f in D1_ISLEV]
            son = [ln for ln in ulog.strip().splitlines() if re.match(r"^\w*(Error|Exception)\b", ln)]
            hata = son[-1][:200] if son else "derleme hatası"
            k = D1_ISLEV[fn[-1]] if fn else None
            if k == "amfi":
                amfi_sorun = amfi_sorun or f"Dönem 1 derlenirken okunamadı ({hata}). Düzeni değişmiş olabilir."
            elif k:
                ekle(1, k, f"Okunurken hata çıktı ({hata}). Dosyanın düzeni değişmiş olabilir.", d1_etki)
            else:
                ekle(1, None, f"Dönem 1 derlenemedi ({hata}).", d1_etki, ad="Dönem 1 (bütün dosyaları)", url="")

    # Dönem 2–6 ve İngilizce Tıp Dönem 1–6 (tools/multi/build_all.py --rapor)
    mr = jsonoku(os.path.join(out, "rapor_multi.json"))
    mcode = (steps.get("multi") or {}).get("outputs", {}).get("code", "0")
    amfi_donem = []
    if mr is None and mcode not in ("0", ""):
        ekle(0, None, "Dönem 2–6 ve İngilizce Tıp derleyicisi rapor yazamadan durdu.",
             "Dönem 2–6 ve İngilizce Tıp güncellenmedi; önceki hâlleri sitede kalıyor.", ad="Dönem 2–6, İngilizce Tıp", url="")
    for r in (mr or {}).get("donemler", []):
        n = r["donem"]
        etki = f"{dad(n)} güncellenmedi; sitedeki {dad(n)} programı önceki hâliyle kalıyor (bu dönemin hiçbir dosyasındaki değişiklik yansımıyor)." \
            if r.get("korundu") else f"{dad(n)} sitede yok (önceki hâli de bulunamadı)."
        for k, e in (r.get("indirilemeyen") or {}).items():
            if k == "amfi":
                amfi_donem.append(n)
                continue
            ekle(n, k, f"İndirilemedi ya da açılamadı ({hata_tr(e)[:160]}).", etki)
        for k, e in (r.get("istege_bagli") or {}).items():
            ekle(n, k, f"İndirilemedi ya da açılamadı ({hata_tr(e)[:160]}).",
                 (f"{dad(n)}{dek(n)} geri kalanı güncellendi; PDÖ grupları ve oturumları (eğitici, salon) önceki hâliyle kullanılıyor."
                  if k == "pdo" else
                  f"{dad(n)}{dek(n)} geri kalanı güncellendi; PDÖ telafi oturumları önceki hâliyle kullanılıyor."
                  if k == "pdo_telafi" else
                  f"{dad(n)}{dek(n)} geri kalanı güncellendi; Türkçe listede patoloji/mikrobiyoloji grubu olmayan öğrencilere "
                  "grubunu teyit etmesi için not gösteriliyor."
                  if k == "mikpat_liste_en" else
                  f"{dad(n)}{dek(n)} geri kalanı güncellendi; bu dosyadaki bilgiler (konu, öğretim üyesi, yer) önceki hâliyle kullanılıyor.")
                 if (n, k) in OPTIONAL else etki)
        for sayi, (bulunan, gereken) in (r.get("kontrol") or {}).items():
            for k in SAYI_DOSYA.get(n, {}).get(sayi, []) or [None]:
                msg = f"Kontrolden geçemedi: {bulunan} {SAYI_AD.get(sayi, sayi)} okundu (en az {gereken} beklenir). Dosyanın düzeni değişmiş olabilir."
                if k:
                    ekle(n, k, msg, etki)
                else:
                    ekle(n, None, msg, etki, ad=dad(n), url="")
        if r.get("degisim_tut"):
            ekle(n, None, f"Programda ani ve büyük bir kayıp görüldü: {'; '.join(r.get('degisim') or [])[:300]}.",
                 etki + " " + ONAY_NOTU.format(n=n), ad=f"{dad(n)} (değişim bekçisi)", url="")
        if r.get("hata"):
            k = r.get("son_dosya")
            if k == "amfi":
                amfi_donem.append(n)
            elif k:
                ekle(n, k, f"Okunurken hata çıktı ({hata_tr(r['hata'])[:180]}). Dosyanın düzeni değişmiş olabilir.", etki)
            else:
                ekle(n, None, f"Derlenemedi ({hata_tr(r['hata'])[:180]}).", etki, ad=f"{dad(n)} (bütün dosyaları)", url="")
    if amfi_sorun or amfi_donem:
        etkiler = (["Dönem 1"] if amfi_sorun and fcode != "0" else []) + [dad(n) for n in sorted(set(amfi_donem), key=dsira)]
        ekle(0, "amfi", amfi_sorun or "İndirilemedi ya da okunamadı.",
             (", ".join(etkiler) + " güncellenmedi; " + ("önceki hâlleri" if len(etkiler) > 1 else "önceki hâli") + " sitede kalıyor.")
             if etkiler else "Amfi salonları güncellenmedi.")

    # Sınav kuralları ve kredi dosyaları (14 günde bir, tools/watch.py --rapor)
    if kurallar == "1":
        w = jsonoku(os.path.join(out, "watch_rapor.json")) or {}
        for x in w.get("acilamayan", []):
            m = re.match(r"(İngilizce Tıp )?Dönem (\d)", x["ad"])
            n = (f"i{m.group(2)}" if m.group(1) else int(m.group(2))) if m else 0
            ekle(n, None, f"Açılamadı ({hata_tr(x['hata'])[:160]}).",
                 "Program etkilenmez; dosya açılana kadar her tam güncellemede yeniden denenir. "
                 "Değişip değişmediği (Sınav·Not kuralları/kredileri) bu sürede anlaşılamıyor.",
                 ad=x["ad"], url=link(x["tur"], x["ref"]))

    # Sınav·Not: Dönem 1–3'ün elle yazılmış sınav tarihleri (index.html, SD_TR/SD_EN) derlenen programla uyuşuyor mu?
    # (test/sinav_tablosu.mjs). Program sekmesi kendiliğinden güncellenir ama bu tablo elle güncellenmelidir.
    st = jsonoku(os.path.join(out, "sinav_tablosu.json"))
    if st is None and (steps.get("sinavnot") or {}).get("outputs", {}).get("code") == "2":
        ekle(0, None, "Sınav·Not tarih tablosu denetlenemedi (betik index.html'deki tabloyu okuyamadı).",
             "Program etkilenmez; Sınav·Not tarihlerinin programla uyuşup uyuşmadığı bu sefer anlaşılamadı.",
             ad="Sınav·Not sınav tarihleri (index.html)", url="")
    for u in (st or {}).get("uyusmazlik", []):
        m = re.match(r"(İngilizce Tıp )?Dönem (\d)", u.get("program", ""))
        n = (f"i{m.group(2)}" if m.group(1) else int(m.group(2))) if m else 0
        g = u.get("gun", "")
        # sorunun anahtarı ilk 40 harften çıkar: tarih başta (her uyuşmazlık ayrı sorun sayılsın)
        ekle(n, None, f"{g} Sınav·Not tablosu ile program farklı: {u.get('tur', '')} ({'; '.join(u.get('yer') or [])[:140]}).",
             "Program sekmesi doğru; Sınav·Not sayfasındaki sınav tarihi eski kalmış olabilir. index.html'deki "
             + ("SD_EN" if m and m.group(1) else "SD_TR") + " tablosu güncellenmeli.",
             ad="Sınav·Not sınav tarihleri (index.html)", url="")

    # Kaynak bekçisi: Hemsefer'in okuduğu dosya fakültenin sayfasında artık yok (yerine yeni dosya konmuş olabilir)
    kb = kaynak_bekci(out)
    for x in kb.get("eksik") or []:
        ekle(0, None, "Hemsefer'in okuduğu dosya fakültenin öğrenci sayfasında ve klasörlerinde artık yok"
             + (f" (önceki yeri: {x['onceki_yer']})" if x.get("onceki_yer") else "") + ".",
             "Fakülte dosyayı yenisiyle değiştirmiş olabilir; Hemsefer eski dosyayı okumaya devam ediyor. Fakültenin sayfasındaki "
             "yeni dosya bulunup Hemsefer'in kaynak kimliği güncellenmeli.", ad=x.get("aciklama") or "Kaynak dosya",
             url=kaynak_link(x.get("kimlik", "")))
    try:
        son = dt.datetime.strptime(kb.get("son_basarili") or "", "%Y-%m-%d %H:%M")
        if kb and not kb.get("basarili") and (dt.datetime.now(TZ).replace(tzinfo=None) - son).total_seconds() > 26 * 3600:
            ekle(0, None, "Fakültenin öğrenci sayfaları 1 günden uzun süredir taranamıyor (kaynak bekçisi).",
                 "Program etkilenmez; fakülte yeni bir dosya yüklerse ya da okunan dosyayı kaldırırsa bu süre içinde fark edilmez.",
                 ad="Kaynak bekçisi", url="https://ogrenci-istanbultip.istanbul.edu.tr/tr/")
    except ValueError:
        pass

    # kod kapısı ve yayın sonrası canlı doğrulama
    if tam and (steps.get("kodtest") or {}).get("outputs", {}).get("code") not in (None, "", "0"):
        ekle(0, None, "Kod testleri geçmedi (birim testleri ya da betik sözdizimi); site bu güncellemede yayınlanmadı.",
             "Veriler depoya kaydedildi ama site önceki hâliyle açılıyor. Son kod değişikliği gözden geçirilmeli.",
             ad="Kod testi (tools/kod_testi.sh)", url="")
    for x in (jsonoku(os.path.join(out, "canli_dogrula.json")) or {}).get("sorun") or []:
        ekle(0, None, f"Yayından sonra canlı sitede doğrulanamadı: {x[:200]}.",
             "Cloudflare'e yükleme bitti ama canlı site yeni veriyi sunmuyor olabilir.", ad="Canlı doğrulama (hemsefer.com)", url="https://hemsefer.com/")

    # siteye yansıma: depoya kayıt ve yayın
    if (steps.get("kaydet") or {}).get("outcome") == "failure":
        ekle(0, None, "Derlenen veriler depoya kaydedilemedi.", "Bu güncellemedeki hiçbir değişiklik siteye yansımadı.", ad="Depoya kayıt", url="")
    if (steps.get("yayin") or {}).get("outcome") == "failure":
        ekle(0, None, "Site Cloudflare'e yüklenemedi.", "Bu güncellemedeki değişiklikler siteye yansımadı; site önceki hâliyle açılıyor.",
             ad="Siteyi yayınlama (Cloudflare)", url="")
    return S


def degisenler(out, kurallar):
    """Sınav kuralları / kredi dosyası değiştiyse (sorun değil, bir kerelik haber): [(ad, bağlantı)]"""
    if kurallar != "1":
        return []
    w = jsonoku(os.path.join(out, "watch_rapor.json")) or {}
    return [(x["ad"], link(x["tur"], x["ref"])) for x in w.get("degisen", [])]


def metin(S, zaman, run_url, sahip):
    grup = {}
    for x in S:
        grup.setdefault(x["donem"], []).append(x)
    L = [f"@{sahip} Otomatik güncellemede sorun var ({zaman}, İstanbul saati).", ""]
    for n in sorted(grup, key=dsira):
        L.append(f"### {dad(n) if n else 'Bütün dönemler / genel'}")
        for x in grup[n]:
            ad = f"[{x['dosya']}]({x['link']})" if x["link"] else x["dosya"]
            L.append(f"- **{ad}**: {x['sorun']}  ")
            L.append(f"  Sonuç: {x['etki']}")
        L.append("")
    L.append(f"Ayrıntılı günlük: {run_url}")
    L.append("")
    L.append("Sorun giderilince bu kayıt kendiliğinden kapanır ve haber verilir. Sorun sürerse günde bir kez hatırlatılır.")
    return "\n".join(L)


def baslik(S):
    dons = sorted({x["donem"] for x in S if x["donem"]}, key=dsira)
    if len(S) == 1:
        x = S[0]
        return f"{BASLIK}: {dad(x['donem']) + ' · ' if x['donem'] else ''}{x['dosya']}"
    return f"{BASLIK}: " + (", ".join(dad(d) for d in dons) if dons else "genel") + f" ({len(S)} sorun)"


class GH:
    def __init__(self, repo, token):
        self.repo, self.token = repo, token

    def __call__(self, method, path, body=None):
        req = urllib.request.Request(f"https://api.github.com/repos/{self.repo}{path}", method=method,
                                     data=json.dumps(body).encode() if body is not None else None,
                                     headers={"Authorization": f"Bearer {self.token}", "Accept": "application/vnd.github+json",
                                              "X-GitHub-Api-Version": "2022-11-28", "Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=30) as r:
            t = r.read()
            return json.loads(t) if t else None


def govde(metin_, imza, son_bildirim, son_kontrol):
    return f"{metin_}\n\n{ISARET}\n<!-- imza:{imza} -->\n<!-- son_bildirim:{son_bildirim} -->\n<!-- son_kontrol:{son_kontrol} -->\n" \
           f"\n_Son kontrol: {son_kontrol}_"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="out")
    ap.add_argument("--deneme", action="store_true")
    ap.add_argument("--yazdir", action="store_true")
    a = ap.parse_args()
    steps = json.loads(os.environ.get("STEPS") or "{}")
    now = dt.datetime.now(TZ)
    zaman = now.strftime("%d.%m.%Y %H:%M")
    repo, sahip = os.environ.get("GITHUB_REPOSITORY", ""), os.environ.get("SAHIP") or os.environ.get("GITHUB_REPOSITORY_OWNER", "")
    run_url = f"{os.environ.get('GITHUB_SERVER_URL', 'https://github.com')}/{repo}/actions/runs/{os.environ.get('GITHUB_RUN_ID', '')}"
    gh = GH(repo, os.environ.get("GITHUB_TOKEN", ""))

    if a.deneme:
        S = [{"anahtar": "deneme", "donem": 3, "dosya": ADLAR[(3, "ogruye_A")], "link": dosya(3, "ogruye_A")[1],
              "sorun": "İndirilemedi ya da açılamadı (ÖRNEK: bu bir denemedir, gerçek bir sorun yok).",
              "etki": "Dönem 3 güncellenmedi; sitedeki Dönem 3 programı önceki hâliyle kalıyor."}]
        t = "**Bu bir denemedir; gerçek bir sorun yok.** Bir sorun olduğunda e-posta böyle görünecek.\n\n" + metin(S, zaman, run_url, sahip)
        if a.yazdir:
            print(t)
            return 0
        iss = gh("POST", "/issues", {"title": "Deneme: " + baslik(S), "body": t})
        gh("PATCH", f"/issues/{iss['number']}", {"state": "closed", "state_reason": "completed"})
        print(f"deneme bildirimi gönderildi: {iss['html_url']}")
        return 0

    S = topla(a.out, steps, os.environ.get("MOD", ""), os.environ.get("DEVAM", ""), os.environ.get("KURALLAR", ""))
    B = degisenler(a.out, os.environ.get("KURALLAR", ""))
    if B and not a.yazdir:   # bir kerelik haber: ayrı kayıt açılıp kapanır (e-posta gider)
        t = (f"@{sahip} Şu dosyaların içeriği değişti ({zaman}). Sınav·Not sayfasındaki sınav kuralları ve krediler bu dosyalardan "
             "otomatik işlenmiyor; elle gözden geçirilmeleri gerekir:\n\n" + "\n".join(f"- [{ad}]({u})" for ad, u in B) + f"\n\nGünlük: {run_url}")
        iss = gh("POST", "/issues", {"title": "Hemsefer: sınav kuralları / kredi dosyası değişti", "body": t})
        gh("PATCH", f"/issues/{iss['number']}", {"state": "closed", "state_reason": "completed"})
        print(f"değişen kural/kredi dosyası bildirildi: {iss['html_url']}")
    DU = degisim_uyarilari(a.out)   # yayınlanan ama dikkat çekici kayıp: bir kerelik haber
    if DU:
        t = (f"@{sahip} Programda dikkat çekici bir azalma görüldü ve yayınlandı ({zaman}). Kaynaktaki gerçek bir değişiklik "
             "olabilir; fakültenin asıl programıyla karşılaştırılması önerilir:\n\n" + "".join(f"- **{d}:** {m}\n" for d, m in DU) + f"\nGünlük: {run_url}")
        if a.yazdir:
            print(t)
        else:
            iss = gh("POST", "/issues", {"title": "Hemsefer: programda dikkat çekici değişiklik (yayınlandı)", "body": t})
            gh("PATCH", f"/issues/{iss['number']}", {"state": "closed", "state_reason": "completed"})
            print(f"dikkat çekici değişiklik bildirildi: {iss['html_url']}")
    KB = jsonoku(os.path.join(a.out, "kaynak_bekci.json")) or {}   # yalnız bu çalışmadaki tarama (bir kerelik haber)
    if KB.get("yeni") or KB.get("kalkan"):
        t = (f"@{sahip} Fakültenin öğrenci sayfalarındaki program, uygulama, amfi, ölçme ya da kredi bölümlerinde dosya değişikliği "
             f"var ({zaman}). Hemsefer yalnız tanıdığı dosyaları okur; yeni dosyanın programı etkileyip etkilemediğine (ör. yeni sürüm, "
             "telafi listesi) bakılmalı:\n\n"
             + "".join(f"- **Yeni:** [{x.get('ad') or x['kimlik']}]({kaynak_link(x['kimlik'])}) · {x.get('yer', '')}\n" for x in KB.get("yeni") or [])
             + "".join(f"- **Kaldırıldı:** {x.get('ad') or x['kimlik']} · {x.get('yer', '')}"
                       + (f" (Hemsefer bunu okuyor: {x['okunuyor']})" if x.get("okunuyor") else "") + "\n" for x in KB.get("kalkan") or [])
             + f"\nGünlük: {run_url}")
        if a.yazdir:
            print(t)
        else:
            iss = gh("POST", "/issues", {"title": "Hemsefer: fakültenin sayfasında yeni ya da kaldırılmış dosya", "body": t})
            gh("PATCH", f"/issues/{iss['number']}", {"state": "closed", "state_reason": "completed"})
            print(f"fakülte sayfasındaki dosya değişikliği bildirildi: {iss['html_url']}")
    tam = os.environ.get("DEVAM") == "1"
    for x in S:
        print(f"::error title={dad(x['donem']) if x['donem'] else 'Genel'} · {x['dosya']}::{x['sorun']} {x['etki']}")
    if a.yazdir:
        print(metin(S, zaman, run_url, sahip) if S else "Sorun yok.")
        return 0
    if not S and not tam:
        print("Hızlı kontrol: bildirilecek sorun yok.")
        return 0

    acik = [i for i in gh("GET", "/issues?state=open&per_page=100") or []
            if "pull_request" not in i and ISARET in (i.get("body") or "") and (i.get("user") or {}).get("login") == "github-actions[bot]"]
    iss = acik[0] if acik else None
    imza = hashlib.sha256("\n".join(sorted(x["anahtar"] for x in S)).encode()).hexdigest()[:16]
    stamp = now.strftime("%Y-%m-%d %H:%M")
    if not S:
        if iss:
            gh("POST", f"/issues/{iss['number']}/comments", {"body": f"@{sahip} ✅ Sorun giderildi ({zaman}): bütün dosyalar hatasız indirilip işlendi "
                                                                       f"ve site güncellendi.\n\nGünlük: {run_url}"})
            gh("PATCH", f"/issues/{iss['number']}", {"state": "closed", "state_reason": "completed"})
            print(f"sorun kapatıldı: {iss['html_url']}")
        else:
            print("Sorun yok.")
        return 0
    t = metin(S, zaman, run_url, sahip)
    if not iss:
        iss = gh("POST", "/issues", {"title": baslik(S), "body": govde(t, imza, stamp, stamp)})
        print(f"sorun açıldı (e-posta gider): {iss['html_url']}")
        return 0
    b = iss.get("body") or ""
    eski = (re.search(r"<!-- imza:(\w+) -->", b) or [None, ""])[1]
    son = (re.search(r"<!-- son_bildirim:([\d\- :]+) -->", b) or [None, stamp])[1]
    try:
        gecen = (now.replace(tzinfo=None) - dt.datetime.strptime(son, "%Y-%m-%d %H:%M")).total_seconds() / 3600
    except ValueError:
        gecen = 99
    if eski != imza:
        gh("PATCH", f"/issues/{iss['number']}", {"title": baslik(S), "body": govde(t, imza, stamp, stamp)})
        gh("POST", f"/issues/{iss['number']}/comments", {"body": "**Sorunlar değişti.** Güncel liste:\n\n" + t})
        print(f"sorun güncellendi (e-posta gider): {iss['html_url']}")
    elif gecen >= 23.5:
        gh("PATCH", f"/issues/{iss['number']}", {"body": govde(t, imza, stamp, stamp)})
        gh("POST", f"/issues/{iss['number']}/comments", {"body": "**Sorun sürüyor** (günlük hatırlatma).\n\n" + t})
        print(f"günlük hatırlatma (e-posta gider): {iss['html_url']}")
    else:
        gh("PATCH", f"/issues/{iss['number']}", {"body": govde(t, imza, son, stamp)})
        print(f"sorun sürüyor, yeni e-posta yok (son bildirim {son}): {iss['html_url']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
