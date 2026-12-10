"""Kaynak bekçisi: fakülte yeni bir dosya yüklerse ya da Hemsefer'in okuduğu dosyayı sayfasından kaldırırsa haber verir.

Hemsefer kaynakları sabit dosya kimlikleriyle okur. Fakülte bir programı düzenlemek yerine yeni dosya olarak
yükleyip sayfasına bağlarsa Hemsefer eski dosyada kalır ve hiçbir hata görünmez (ör. 2026 Aralık: seçmeli ders amfi
programı yeni dosyaya taşınmıştı; Dönem 1 PDÖ telafi listesi hiç okunmamıştı). Bu betik fakültenin öğrenci
sayfalarını (Türkçe Dönem 1–6, İngilizce Class 1–6, amfi ve seçmeli amfi programı) ve oradaki Drive klasörlerini
tarar, bulduğu dosyaları önceki taramayla (tools/kaynak_envanter.json) ve Hemsefer'in okuduğu dosyalarla karşılaştırır:

  yeni        : program/uygulama/amfi/ölçme/kredi bölümlerinde daha önce görülmemiş dosya (bir kerelik haber)
  kalkan      : aynı bölümlerden kaldırılmış dosya (bir kerelik haber)
  eksik       : Hemsefer'in okuduğu bir dosya artık fakültenin sayfasında/klasöründe yok (sorun: giderilene kadar sürer)

Yalnız başarıyla listelenen sayfa ve klasörler karşılaştırılır (o an açılamayan klasör için karar verilmez).
Dosya adları dışında hiçbir içerik okunmaz; öğrenci bilgisi yazılmaz.

Kullanım: python3 tools/kaynak_bekci.py --envanter tools/kaynak_envanter.json --out out/kaynak_envanter.json --rapor out/kaynak_bekci.json
"""
import argparse
import datetime as dt
import html
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

UA = {"User-Agent": "curl/8.5.0", "Accept": "*/*"}   # fakülte sitesi tarayıcı kimliğiyle kısa bir ara sayfa döndürüyor
SITE = "https://ogrenci-istanbultip.istanbul.edu.tr"
SAYFALAR = [(f"tr{n}", f"{SITE}/tr/content/donem-{n}/") for n in range(1, 7)] + \
           [(f"en{n}", f"{SITE}/en/content/class-{n}/") for n in range(1, 7)] + \
           [("amfi", f"{SITE}/tr/content/amfi-programi/"), ("secmeli", f"{SITE}/tr/content/secmeli-ders-amfi-programi/")]
# haber verilecek bölümler (ders notları, tanıtım, duyuru gibi bölümlerdeki yeni dosyalar haber verilmez)
ILGILI = re.compile(r"Ders Program|Timetable|Uygulama|Practical|Amfi|Seçmeli|Ölçme|Measurement|Kredi|Credits|Rotasyon|Rotation",
                    re.I)
KIMLIK = re.compile(r"(?:embeddedfolderview\?id=|/folders/|/d/|open\?id=|[?&]id=)([A-Za-z0-9_-]{20,})")
CDN = re.compile(r"https?://cdn\.istanbul\.edu\.tr/FileHandler2\.ashx\?f=[^\"'\s<>]+")
EN_COK_KLASOR = 250


def get(u, tries=3):
    err = None
    for i in range(tries):
        try:
            return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=40).read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            if 400 <= e.code < 500:   # erişim kapalı ya da bağlantı kırık: yeniden denemek değiştirmez
                raise
            err = e
        except Exception as e:  # noqa: BLE001
            err = e
        time.sleep(2 + 3 * i)
    raise err


def bolum(s, pos):
    """Bağlantının içinde bulunduğu açılır bölümün başlığı (sayfadaki en yakın önceki düğme yazısı)."""
    bs = re.findall(r"<button[^>]*>\s*([^<]{2,120}?)\s*</button>", s[max(0, pos - 2500):pos])
    return html.unescape(bs[-1]).strip() if bs else ""


def sayfa_baglantilari(s):
    """-> [(kimlik, tür, bölüm)]  tür: klasor | dosya | cdn"""
    out, gor = [], set()
    for m in KIMLIK.finditer(s):
        u = s[max(0, m.start() - 60):m.end()]
        tur = "klasor" if ("embeddedfolderview" in u or "/folders/" in u) else "dosya"
        if m.group(1) not in gor:
            gor.add(m.group(1))
            out.append((m.group(1), tur, bolum(s, m.start())))
    for m in CDN.finditer(s):
        url = html.unescape(m.group(0))
        if url not in gor and not re.search(r"\.(png|jpe?g|gif|svg)$", url, re.I):
            gor.add(url)
            out.append((url, "cdn", bolum(s, m.start())))
    return out


def klasor_listesi(h):
    """embeddedfolderview sayfası -> [(kimlik, tür, ad)]"""
    out = []
    for m in re.finditer(r'<div class="flip-entry" id="entry-([A-Za-z0-9_-]+)".*?<a href="([^"]+)".*?'
                         r'<div class="flip-entry-title">(.*?)</div>', h, re.S):
        i, href, ad = m.groups()
        out.append((i, "klasor" if "/folders/" in href else "dosya", html.unescape(ad).strip()))
    return out


def tara():
    """-> envanter {kimlik: {ad, yer, kap, tur}}, listelenen kaplar (sayfa adı ya da klasör kimliği), hatalar"""
    env, tamam, hata = {}, set(), []
    kuyruk = []
    for ad, url in SAYFALAR:
        try:
            s = html.unescape(get(url))
        except Exception as e:  # noqa: BLE001
            hata.append(f"{ad}: {str(e)[:80]}")
            continue
        if len(s) < 20000:   # ara sayfa ya da hata sayfası
            hata.append(f"{ad}: sayfa eksik geldi ({len(s)} bayt)")
            continue
        tamam.add(ad)
        for k, tur, b in sayfa_baglantilari(s):
            yer = f"{ad}: {b}" if b else ad
            if tur == "klasor":
                kuyruk.append((k, yer, 0))
            else:
                env.setdefault(k, {"ad": "", "yer": yer, "kap": ad, "tur": tur})
    def liste(j):
        k, yer, derin = j
        try:
            return j, klasor_listesi(get(f"https://drive.google.com/embeddedfolderview?id={k}")), None
        except Exception as e:  # noqa: BLE001
            return j, None, str(e)[:60]

    gor = set()
    with ThreadPoolExecutor(max_workers=8) as ex:   # klasörler katman katman, paralel listelenir
        while kuyruk and len(gor) < EN_COK_KLASOR:
            katman = []
            for j in kuyruk:
                if j[0] not in gor and j[2] <= 3 and len(gor) < EN_COK_KLASOR:
                    gor.add(j[0])
                    katman.append(j)
            kuyruk = []
            for (k, yer, derin), ogeler, h in ex.map(liste, katman):
                if h:
                    hata.append(f"klasör {yer}: {h}")
                    continue
                tamam.add(k)
                for i, tur, ad in ogeler:
                    if tur == "klasor":
                        kuyruk.append((i, f"{yer} / {ad}", derin + 1))
                    else:
                        env[i] = {"ad": ad, "yer": yer, "kap": k, "tur": tur}
    return env, tamam, hata


def okunanlar():
    """Hemsefer'in okuduğu bütün dosyalar: {kimlik ya da adres: açıklama}"""
    from multi.build_all import SOURCES, SOURCES_EN, AMFI
    import rapor
    import watch
    u = {}
    for d, m in list(SOURCES.items()) + list(SOURCES_EN.items()):
        for k, (_, i) in m.items():
            u.setdefault(i, f"{rapor.dad(d) if hasattr(rapor, 'dad') else d} · {k}")
    u.setdefault(AMFI[1], "Haftalık amfi programı")
    for k, v in rapor.D1.items():
        u.setdefault(v[1], f"Dönem 1 · {v[0]}")
    for k, ad, tur, ref in watch.FILES:
        u.setdefault(ref, ad)
    return u


def karsilastir(eski, yeni, tamam, okunan):
    """eski/yeni: {kimlik: {ad, yer, kap}} -> yeni, kalkan, eksik listeleri"""
    rapor = {"yeni": [], "kalkan": [], "eksik": []}
    for k, v in yeni.items():
        if k not in eski and ILGILI.search(v["yer"]) and k not in okunan:
            rapor["yeni"].append({"kimlik": k, **v})
    for k, v in eski.items():
        if k not in yeni and v.get("kap") in tamam and ILGILI.search(v.get("yer", "")):
            rapor["kalkan"].append({"kimlik": k, **v, "okunuyor": okunan.get(k)})
    for k, aciklama in okunan.items():
        if k in yeni:
            continue
        v = eski.get(k)
        # karar yalnız dosyanın önceki yeri bu sefer listelenebildiyse verilir (ya da daha önce hiç görülmediyse ve
        # bütün sayfalar açıldıysa: Hemsefer'in okuduğu dosya fakültenin hiçbir sayfasında yok)
        if (v and v.get("kap") in tamam) or (not v and all(a in tamam for a, _ in SAYFALAR)):
            rapor["eksik"].append({"kimlik": k, "aciklama": aciklama, "onceki_yer": (v or {}).get("yer", "")})
    return rapor


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--envanter", required=True, help="önceki tarama (depoda)")
    ap.add_argument("--out", required=True, help="yeni tarama (başarılıysa depoya kaydedilir)")
    ap.add_argument("--rapor", required=True)
    a = ap.parse_args()
    simdi = dt.datetime.now(dt.timezone(dt.timedelta(hours=3))).strftime("%Y-%m-%d %H:%M")
    onceki = json.load(open(a.envanter, encoding="utf-8")) if os.path.exists(a.envanter) else {}
    eski = onceki.get("dosyalar") or {}
    env, tamam, hata = tara()
    okunan = okunanlar()
    yeterli = sum(1 for x, _ in SAYFALAR if x in tamam) >= len(SAYFALAR) - 2 and len(env) >= 50
    r = {"zaman": simdi, "hata": hata, "basarili": yeterli, "son_basarili": onceki.get("son_basarili", "")}
    if yeterli:
        # ilk tarama (önceki envanter yok): yalnız kaydedilir, "yeni dosya" haberi verilmez
        r.update(karsilastir(eski, env, tamam, okunan) if eski else {"yeni": [], "kalkan": [], "eksik": []})
        if not eski:
            r["eksik"] = [{"kimlik": k, "aciklama": v, "onceki_yer": ""} for k, v in okunan.items() if k not in env]
        # açılamayan klasörlerdeki eski kayıtlar korunur (bir sonraki taramada yeniden karşılaştırılır)
        kayit = {k: v for k, v in eski.items() if v.get("kap") not in tamam}
        kayit.update(env)
        json.dump({"son_basarili": simdi, "dosyalar": dict(sorted(kayit.items()))}, open(a.out, "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1)
        r["son_basarili"] = simdi
    json.dump(r, open(a.rapor, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    n_sayfa = sum(1 for x, _ in SAYFALAR if x in tamam)
    print(f"sayfa {n_sayfa}/{len(SAYFALAR)}, klasör {len(tamam) - n_sayfa}, "
          f"dosya {len(env)}; yeni {len(r.get('yeni', []))}, kalkan {len(r.get('kalkan', []))}, eksik {len(r.get('eksik', []))}"
          + ("" if yeterli else " · TARAMA YETERSİZ, karar verilmedi") + (f"; açılamayan: {len(hata)}" if hata else ""))
    for k in ("yeni", "kalkan", "eksik"):
        for x in r.get(k, []):
            print(f"  {k}: {x.get('yer') or x.get('onceki_yer', '')} · {x.get('ad') or x.get('aciklama', '')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
