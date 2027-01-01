"""Türkçe Tıp Dönem 2–6 ve İngilizce Tıp Dönem 1–6 verisini indirir, derler, kontrol eder;
d2.json … d6.json, i1.json … i6.json ve ogr.json (giriş dizini) üretir.

Kullanım:
  python3 tools/multi/build_all.py --d1 out/data.json --prev . --out out [--cache DİZİN] [--only 2,3,i1]

- Dönem anahtarları: 2..6 Türkçe Tıp (dosya d<n>.json, derleyici multi/d<n>.py), "i1".."i6" İngilizce Tıp
  (dosya i<n>.json, derleyici multi/e<n>.py). Giriş dizininde kayıt anahtarı "2".."6" ve "i1".."i6".

- Her dönem bağımsızdır: biri indirilemez/okunamaz ya da kontrolden geçemezse o dönemin önceki dosyası
  korunur, diğerleri yine yayınlanır; betik sonunda hata koduyla çıkar (GitHub sahibine haber verir).
- Öğrenci numaraları yayınlanan dosyalara açık yazılmaz: Dönem 1 ile aynı tuz ve PBKDF2 ile karma alınır.
"""
import argparse
import datetime as dt
import hashlib
import json
import os
import sys
import traceback
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from multi import common  # noqa: E402
from multi import d2 as d2mod  # noqa: E402
from multi.eng import pdo2_notu  # noqa: E402
from multi import degisim  # noqa: E402
from multi import pdo_telafi  # noqa: E402

SOURCES = {
    2: {"ogrenci": ("sheet", "1JKQHtNaOixMEVFfWKdo1vh2MKISbMaXMWQjDMl_gAAM"),
        "ders": ("sheet", "1JMxqm8dnckDKS_EVS6GFut2BDjS63khIjQEzVhAOrj8"),
        "uyg": ("sheet", "1SezCE6ZoHcNScL7Z1epqJQ9Q8B6GMFeO0ykp16Jr0rw"),
        "dikey": ("xlsx", "1-EigEZue7FVRoRxx0J_FXcZxypVbozVD"),   # Dikey Koridor 2 uygulama takvimi (konu/hoca/yer)
        "pdo": ("xlsx", "1XCwSQVJ223NIv-ECBrr_7TFK2vZUMCFi"),     # Metabolizma dilimi PDÖ grup listesi (eğitici, salon)
        "pdo_telafi": ("xlsx", "1_Ic_THcHd64JJ6uKPS74VPTYTMgnNCru")},   # aynı dilimin PDÖ telafi listesi (Türkçe ve İngilizce Tıp birlikte)
    3: {"ogrenci": ("sheet", "1qL-nbVICZHUK6mKP1xSuYIZiUOD3V_YeKUxNNxYsn-g"),
        "ders_A": ("sheet", "1Wk9h1Z3duYvQRX-krrDQ2xHXbmWk0j-VPNPU5y5Aj7A"),
        "ders_B": ("sheet", "1wlquiW3pDRiHzNp8mfFdGGzudfwF_3nyvkkygmHG-nU"),
        "hastabasi_A": ("docx", "1rpk7f6_PMCEVoc-XJgkrBd-iniCHa6DR"),
        "hastabasi_B": ("docx", "16aPxVb1MpfZTb0VwQKhlcoIWGEdhblDe"),
        "mikpat_liste": ("xlsx", "1GMjvjXkkgFKl7hh3yzzEqJXE6VLuLKJY"),
        "mikpat_prog": ("docx", "1IOx-_LE8ESpTCT8qH09DI66TPtyQW9es"),
        "ogruye_A": ("xlsx", "1YluyIWyOjjoL7JGpQXTUiGOROGaSpMIw"),
        "ogruye_B": ("xlsx", "1jlkhFvrStcKAsyO_cGb8Lk5xhDgk0hNh")},
    4: {"ogrenci": ("xlsx", "16pF6yxO11f87vriYbFDamUzBTrUiqLlZ"),
        "ders": ("xlsx", "17lGAfN665POtwtuIErHJytRt1cFxfJR3")},
    5: {"ogrenci": ("xlsx", "1Y06yoK2BlShF3iy6T4ChVxQW4ijc1aky"),
        "ders": ("xlsx", "1T8NTqJCRFF34HBvIS-DTHja2e15Bi4rf")},
    # Dönem 6: rotasyon tablosu ve öğrenci listesi (fakültenin Dönem 6 sayfasındaki "Ders Programı" klasörü)
    6: {"ogrenci": ("xlsx", "1uae87odanKvUOrhywTtqPN11yy4pgy1Y"),
        "rot": ("xlsx", "1sbQDjCbB2zaDzJjpxmj0i340D9TvTfB5")},
}
# İngilizce Tıp (fakültenin İngilizce Tıp sayfalarındaki dosyalar). Dönem 3 İngilizce öğrencileri Türkçe Dönem 3
# öğrenci listesinin A grubundadır; uygulamaları (hasta başı, öğretim üyesi, mikrobiyoloji-patoloji) Türkçe A grubu
# dosyalarındadır: o dosyalar aynı kimlikle okunur (bir kez indirilir).
SOURCES_EN = {
    "i1": {"ogrenci": ("xlsx", "1l1KksiUa2KEmzBkzdHjk5PtqExiz2eqa"),
           "ders": ("xlsx", "1RM4ejON-FnsDMZHBNGYwoNrtig9PTFBL"),
           "uyg": ("xlsx", "17rceoa2F3sG6YERhr_-uEGO-PR_3MA1S"),     # Medical Skills / uygulama tablosu
           "pdo": ("xlsx", "1QuOwaOkygoXl9VC4gksjFRBQr6KW2yM5")},
    "i2": {"ogrenci": ("xlsx", "1xLEHEnFMoVBK2MaAOAimI779PMneJMSv"),
           "ders": ("sheet", "124piafnwwDABuaDRt_tiOHCQR72HwiYqw_lPxfn3GVU"),
           "uyg": ("sheet", "1SjEJVjfrmDqrCp2HWnsiz_eIlHO7xC5oELQWRqrKbzk"),
           "pdo": ("xlsx", "1iRwPw1T4BAre98WH4vog8FJrAGHZmj6e")},
    # İngilizce Dönem 3: öğrenciler ve uygulamalar Türkçe Dönem 3 kaynaklarından (e3.py), ders programı İngilizce
    "i3": {**{k: SOURCES[3][k] for k in ("ogrenci", "ders_A", "ders_B", "hastabasi_A", "hastabasi_B", "mikpat_liste",
                                         "mikpat_prog", "ogruye_A", "ogruye_B")},
           "ders": ("sheet", "172RQKAcj93egGt8wpz81iSztYqakCrLC89WAdrz2fSo"),
           "mikpat_liste_en": ("xlsx", "1xaX862zas4HaaeRFyC751jT73cSKQvrz")},
    "i4": {"ogrenci": ("xlsx", "1ICAY4dJVFJvJ9DgDN7JkjiigcNj47B2p"),
           "ders": ("xlsx", "13p6n6nn7o99vNMH3bR17jfGF6M_bziV1")},
    "i5": {"ogrenci": ("xlsx", "1UpDlpyRFWpXKQ3LrikIQJEow6Aw3J39j"),
           "ders": ("xlsx", "1QqJv1ulKTcocCBEIQfBUdd4US2Vgmqn4")},
    "i6": {"ogrenci": ("xlsx", "1yKpyHJtgXvn4aFlMRrR82QDT9SPReIrV"),
           "rot": ("xlsx", "1bMuBo3T_oDyntux9ot4ktzAlhZGECI6P")},
}
AMFI = ("sheet", "1uCfBw8_mRI47Am2SrijTiOYP71jl1ZWatu26sXrJLJw")
OPTIONAL = {(2, "dikey"), (2, "pdo"), (2, "pdo_telafi"), ("i3", "mikpat_liste_en")}   # açılamazsa dönem yine derlenir, yalnız bu ek bilgi eksik kalır
TUM = {**SOURCES, **SOURCES_EN}


def sira(k):
    """Türkçe dönemler önce, sonra İngilizce: 2, 3, …, 6, i1, …, i6"""
    return (isinstance(k, str), int(str(k)[-1]))


def onek(k):
    """kaynak ve dosya adlarının öneki: 3 -> d3, "i3" -> i3"""
    return f"d{k}" if isinstance(k, int) else k


def ad(k):
    """okunur ad: 3 -> Dönem 3, "i3" -> İngilizce Tıp Dönem 3"""
    return f"Dönem {k}" if isinstance(k, int) else f"İngilizce Tıp Dönem {k[1]}"


def anahtar(x):
    """--only ve rapor için: "3" -> 3, "i3"/"İ3" -> "i3" """
    x = str(x).strip()
    return int(x) if x.isdigit() else "i" + x[-1]


def drive_file(fid, path):
    url = f"https://drive.usercontent.google.com/download?id={fid}&export=download&confirm=t"
    data = common.fetch(url, timeout=120)
    if data[:2] != b"PK":
        raise RuntimeError(f"{fid} beklenen dosya değil (Drive erişimi?)")
    open(path, "wb").write(data)
    return path


class Src:
    """Kaynakları indirir; --cache verilirse oradaki <dönem>_<anahtar>.json / .xlsx / .docx dosyalarını kullanır."""

    def __init__(self, cache, tmp):
        self.cache, self.tmp, self.mem = cache, tmp, {}

    def get(self, donem, key, spec):
        kind, fid = spec
        name = f"{onek(donem)}_{key}" if donem else key
        if (name, kind) in self.mem:
            return self.mem[(name, kind)]
        if (fid, kind) in self.mem:   # aynı dosya başka bir dönemin kaynağı olarak zaten okundu (İngilizce Dönem 3)
            return self.mem[(fid, kind)]
        if kind == "sheet":
            p = self.cache and os.path.join(self.cache, name + ".json")
            val = json.load(open(p, encoding="utf-8")) if p and os.path.exists(p) else common.gsheet_download(fid)
        else:
            ext = {"xlsx": ".xlsx", "docx": ".docx"}[kind]
            p = self.cache and os.path.join(self.cache, name + ext)
            if not (p and os.path.exists(p)):
                p = drive_file(fid, os.path.join(self.tmp, name + ext))
            val = common.xlsx_grids(p) if kind == "xlsx" else common.docx_tables(p)
        self.mem[(name, kind)] = self.mem[(fid, kind)] = val
        return val


def first(sheets):
    return next(iter(sheets.values()))


class Izle(dict):
    """Derleyicinin en son hangi kaynak dosyayı okuduğunu tutar: derleme hata verirse bildirimde o dosya yazılır."""
    son = None

    def __getitem__(self, k):
        self.son = k
        return super().__getitem__(k)


def baska_donemde(src, d1, prev_ogr, H):
    """-> kayitli(no): numara Dönem 2 dışındaki bir öğrenci listesinde var mı? Listelerden biri okunamazsa bilinemez:
    o zaman yalnız önceki yayında da eklenmiş olanlar kayıtsız sayılır (yanlışlıkla ikinci dönem eklenmez)."""
    nolar, eksik = set(), False
    for d in TUM:
        if d == 2:
            continue
        try:
            for grid in src.get(d, "ogrenci", TUM[d]["ogrenci"]).values():
                nolar |= {common.norm_no(c) for r in grid for c in r if c}
        except Exception:  # noqa: BLE001
            eksik = True

    def kayitli(no):
        h = H(no)
        if no in nolar or h in (d1.get("sk") or {}):
            return True
        return eksik and "kismi" not in prev_ogr.get("sk", {}).get(h, {}).get("2", [])
    return kayitli


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--d1", required=True, help="Dönem 1 data.json (tuz ve Dönem 1 öğrenci karmaları buradan)")
    ap.add_argument("--prev", default=".", help="önceki d2..d6.json ve ogr.json'un bulunduğu dizin")
    ap.add_argument("--out", required=True)
    ap.add_argument("--cache", default=None)
    ap.add_argument("--only", default="")
    ap.add_argument("--rapor", default=None, help="dönem dönem, dosya dosya sorunlar (otomatik güncelleme bildirimi için)")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    tmp = os.path.join(a.out, ".src")
    os.makedirs(tmp, exist_ok=True)
    now = dt.datetime.now(common.TZ)
    d1 = json.load(open(a.d1, encoding="utf-8"))
    kdf = d1["kdf"]
    salt = bytes.fromhex(kdf["salt"])
    H = lambda no: hashlib.pbkdf2_hmac("sha256", no.encode(), salt, kdf["iter"]).hex()[:24]  # noqa: E731
    prev_ogr_p = os.path.join(a.prev, "ogr.json")
    prev_ogr = json.load(open(prev_ogr_p, encoding="utf-8")) if os.path.exists(prev_ogr_p) else {"sk": {}}
    src = Src(a.cache, tmp)
    only = {anahtar(x) for x in a.only.split(",") if x.strip()}
    # kaynaklar önce paralel indirilir; hata olursa aşağıdaki asıl döngü aynı kaynağı yeniden dener ve hatayı orada bildirir
    from concurrent.futures import ThreadPoolExecutor
    jobs = [(0, "amfi", AMFI)] + [(d, k, sp) for d in sorted(TUM, key=sira) if not only or d in only for k, sp in TUM[d].items()]
    def _pre(j):
        try:
            src.get(*j)
        except Exception:  # noqa: BLE001
            src.mem.pop((f"{onek(j[0])}_{j[1]}" if j[0] else j[1], j[2][0]), None)
    with ThreadPoolExecutor(max_workers=6) as ex:
        list(ex.map(_pre, jobs))
    import importlib
    report, failed, students, rapor = {}, [], {}, []
    eski_pdo = {}   # dönem -> True: PDÖ etiketleri önceki giriş dizininden taşınır
    # İngilizce Dönem 2 PDÖ listesinde olup Dönem 2 İngilizce listesinde olmayanlar ({numara: [(grup, oturumlar)]});
    # None: Dönem 2 bu sefer derlenemedi (o zaman önceki yayındaki notlar ve etiketler korunur: pdo2_eski)
    pdo2, pdo2_eski = None, set()
    pdo2_tr = None   # aynısı Türkçe Dönem 2 için (not Türkçe Dönem 3–6'ya düşer; Dönem 2 onlardan önce derlenir)
    # Dönem 2 PDÖ telafi listesi: öğrencileri birden çok dönemde (Türkçe/İngilizce) kayıtlı; oturum hepsinin programına eklenir.
    # Okunamazsa (None) önceki yayındaki telafi oturumları ve etiketleri korunur.
    telafi, telafi_am, telafi_hata, telafi_eski = None, [], None, set()
    try:
        w = []
        telafi = pdo_telafi.oku(src.get(2, "pdo_telafi", SOURCES[2]["pdo_telafi"]), w)
        for x in w:
            print("  uyarı: " + x)
        telafi_am = common.amfi_rows(src.get(0, "amfi", AMFI), 2)[1]
    except Exception as ex:  # noqa: BLE001
        telafi_hata = str(ex)[:200]
        print(f"  uyarı: PDÖ telafi listesi kullanılamadı: {telafi_hata[:120]}")
    # İngilizce Dönem 2 önce derlenir: notu başka İngilizce dönemlere düşer (sıra başka hiçbir şeyi etkilemez)
    for donem in sorted(TUM, key=lambda d: (d != "i2", sira(d))):
        if only and donem not in only:
            continue
        en = isinstance(donem, str)
        prev_p = os.path.join(a.prev, f"{onek(donem)}.json")
        prev = json.load(open(prev_p, encoding="utf-8")) if os.path.exists(prev_p) else None
        rp = {"donem": donem, "ok": False, "indirilemeyen": {}, "istege_bagli": {}, "kontrol": {}, "hata": None, "son_dosya": None,
              "korundu": bool(prev)}
        rapor.append(rp)
        grids = Izle()
        try:
            mod = importlib.import_module(f"multi.e{donem[1]}" if en else f"multi.d{donem}")
            # bütün dosyalar denenir: indirilemeyen/açılamayan her biri ayrı ayrı bildirilir
            for k, spec in TUM[donem].items():
                try:
                    v = src.get(donem, k, spec)
                except Exception as ex:  # noqa: BLE001
                    if (donem, k) not in OPTIONAL:
                        rp["indirilemeyen"][k] = str(ex)[:200]
                        continue
                    print(f"  [{ad(donem)}] uyarı: '{k}' kaynağı açılamadı, onsuz derleniyor: {str(ex)[:120]}")
                    rp["istege_bagli"][k] = str(ex)[:200]
                    grids[k] = None
                    continue
                # Türkçe: E-Tablo ilk sayfa, Excel/Word hepsi. İngilizce derleyiciler sayfaları adıyla seçer: hepsi
                grids[k] = first(v) if spec[0] == "sheet" and not en else v
            try:
                grids["amfi"] = src.get(0, "amfi", AMFI)   # haftalık amfi programı: bütün sayfaları (ilk sayfa haftayı belirler)
                # Dönem 1'deki kuralla aynı: boş ya da yarım gelen amfi programıyla derlenmez (salonlar "kaldırıldı" görünürdü)
                if not isinstance(grids["amfi"], dict) or not any(len(g) > 20 for g in grids["amfi"].values()):
                    raise RuntimeError("amfi programı boş ya da eksik geldi")
            except Exception as ex:  # noqa: BLE001
                rp["indirilemeyen"]["amfi"] = str(ex)[:200]
            if rp["indirilemeyen"]:
                raise RuntimeError("indirilemeyen ya da açılamayan dosya: " + ", ".join(rp["indirilemeyen"]))
            grids.son = None
            data, st, stats, need, warn = mod.build(grids)
            pdo_disi = data.pop("_pdo_disi", None)   # numara içerir: dosyaya yazılmadan hemen alınır
            if en and (data.get("donem") != int(donem[1]) or data.get("en") is not True):
                raise RuntimeError("derleyici yanlış dönem bilgisi yazdı")
            if (en and donem != "i2") or (not en and donem in (3, 4, 5, 6)):
                kaynak = pdo2 if en else pdo2_tr
                if kaynak is not None:
                    hedef = {no: v for no, v in kaynak.items() if no in st and v}
                    if hedef:
                        pdo2_notu(data, st, hedef, tr=not en)
                        warn.append(f"{len(hedef)} öğrenci {'İngilizce ' if en else ''}Dönem 2 PDÖ listesinde de var; teyit notu gösterilecek")
                elif prev:   # İngilizce Dönem 2 bu sefer derlenemedi: önceki yayındaki notlar (etiketleri aşağıda) korunur
                    eski = [t for t in prev.get("teyit") or [] if any(str(g).startswith("teyit:pdo2:") for g in t.get("g") or [])]
                    if eski:
                        data["teyit"] = (data.get("teyit") or []) + [t for t in eski if t not in (data.get("teyit") or [])]
                        pdo2_eski.add(donem)
            if donem == 2 and pdo_disi:   # yalnız PDÖ listesinde olan, başka hiçbir dönemde kayıtlı olmayan öğrenci de girebilsin
                n_yalniz = d2mod.yalniz_pdo_ekle(data, st, pdo_disi, baska_donemde(src, d1, prev_ogr, H))
                if n_yalniz:
                    warn.append(f"{n_yalniz} numara yalnız PDÖ listesinde var (hiçbir öğrenci listesinde yok); PDÖ grubuyla eklendi")
            if donem == 2 and (data.pop("_pdo_hata", None) or grids.get("pdo") is None) and "pdoGroups" not in data:
                # PDÖ listesi indirilemedi ya da okunamadı: önceki yayındaki PDÖ grupları ve öğrencilerin PDÖ etiketleri korunur
                hata = rp["istege_bagli"].get("pdo") or next((w for w in warn if w.startswith("PDÖ listesi kullanılamadı")), "okunamadı")
                rp["istege_bagli"]["pdo"] = hata
                if prev and prev.get("pdoGroups"):
                    data["pdoGroups"] = prev["pdoGroups"]
                    d2mod.pdo_bagla(data["events"], data["amfi"], data["pdoGroups"])
                    eski_pdo[2] = True
                    data["teyit"] = (data.get("teyit") or []) + [t for t in prev.get("teyit") or [] if t.get("g") == ["kismi"]]
            if donem not in (6, "i6"):
                if telafi:
                    n_tel = pdo_telafi.ekle(data, st, telafi, telafi_am, donem)
                    if n_tel:
                        warn.append(f"{n_tel} öğrenci Dönem 2 PDÖ telafi listesinde; oturumları programa eklendi")
                elif prev:
                    data["uyg"] = (data.get("uyg") or []) + [u for u in prev.get("uyg") or [] if u.get("tel")]
                    telafi_eski.add(donem)
            if donem == 2 and telafi_hata:
                rp["istege_bagli"].setdefault("pdo_telafi", telafi_hata)
            if donem in (2, 3):  # seçmeli ders amfi listesi Dönem 1–3 için ortak; her dersin dönem kontenjanı ayrı
                data["secmeli"] = [x for x in (d1.get("secmeli") or []) if x.get(f"d{donem}")]
                data["secNot"] = d1.get("secNot") or ""
            if donem in ("i1", "i2", "i3"):  # İngilizce Tıp Dönem 1–3: Türkçe Tıp'la aynı seçmeli listesi (o dönemin kontenjanı olanlar)
                n = int(donem[1])                 # + fakültenin listesindeki İngilizce Tıp bölümünün dersleri
                data["secmeli"] = [x for x in (d1.get("secmeli") or []) + (d1.get("secmeliEn") or []) if x.get(f"d{n}")]
                data["secNot"] = d1.get("secNot") or ""
            bad = [f"{k}={stats.get(k)} (en az {v})" for k, v in need.items() if (stats.get(k) or 0) < v]
            if bad:
                rp["kontrol"] = {k: [stats.get(k) or 0, v] for k, v in need.items() if (stats.get(k) or 0) < v}
                raise RuntimeError("kontrol başarısız: " + "; ".join(bad))
            # değişim bekçisi: yayındaki hâline göre ani ve büyük kayıp varsa (ör. bir haftanın silinmesi, salonların boş
            # gelmesi) yayın tutulur; küçük ama olağan dışı kayıp yayınlanır ve haber verilir (multi/degisim.py)
            if prev:
                eski_ogr = sum(1 for r in prev_ogr.get("sk", {}).values() if str(donem) in r)
                seviye, ileti, _ = degisim.degerlendir(prev, data, now.date().isoformat(),
                                                       ogrenci=(eski_ogr, len(st)) if eski_ogr else None)
                if seviye == "tut" and not degisim.onaylandi(donem):
                    rp["degisim"], rp["degisim_tut"] = ileti, True
                    raise RuntimeError("değişim bekçisi yayını tuttu: " + "; ".join(ileti))
                if seviye:
                    rp["degisim"] = ileti
                    rp["degisim_onay"] = seviye == "tut"
                    print(f"  [{ad(donem)}] değişim bekçisi {'(onaylandı)' if seviye == 'tut' else 'uyarı'}: " + "; ".join(ileti))
            nch = common.finish(data, prev, now)
            data["schedule"] = d1.get("schedule")
            json.dump(data, open(os.path.join(a.out, f"{onek(donem)}.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
            students[donem] = st
            report[donem] = {"ok": True, **stats, "new_changes": nch, "warnings": len(warn)}
            rp["ok"] = True
            if donem == "i2":
                pdo2 = pdo_disi   # PDÖ listesi okunamadıysa None: önceki notlar korunur
            if donem == 2:
                pdo2_tr = pdo_disi
            for w in warn[:40]:
                print(f"  [{ad(donem)}] uyarı: {w}")
        except Exception as e:  # noqa: BLE001
            traceback.print_exc()
            if not rp["indirilemeyen"] and not rp["kontrol"] and not rp.get("degisim_tut"):   # derleme sırasında hata: en son okunan dosya
                rp["hata"] = f"{type(e).__name__}: {e}"[:300]
                rp["son_dosya"] = getattr(e, "dosya", None) or grids.son
            failed.append(donem)
            report[donem] = {"ok": False, "error": str(e)[:300]}
            if prev:  # önceki yayın korunur
                json.dump(prev, open(os.path.join(a.out, f"{onek(donem)}.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    # giriş dizini: karma -> {dönem: kayıt}
    sk = {}
    for h, rec in (d1.get("sk") or {}).items():
        sk.setdefault(h, {})["1"] = rec
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from hashpool import hash_many
    HM = hash_many({no for st in students.values() for no in st}, salt, kdf["iter"])   # paralel; aynı sonuç
    for donem in sorted(TUM, key=sira):
        if donem in students:
            an = d2mod.anatomi_static() if donem == 2 else None
            for no, tags in students[donem].items():
                h = HM[no]
                if donem == 2:   # anatomi grubu, salonu ve masası (karma ile eşleşir; numara dosyada yok)
                    tags = tags + d2mod.anatomi_tags(h, (an or {}).get("ogr"))
                if eski_pdo.get(donem):   # PDÖ listesi bu sefer okunamadı: önceki PDÖ etiketleri
                    tags = [t for t in tags if not t.startswith("pdo:")] + [t for t in prev_ogr.get("sk", {}).get(h, {}).get(str(donem), []) if t.startswith("pdo:")]
                if donem in pdo2_eski:    # İngilizce Dönem 2 bu sefer derlenemedi: önceki 'teyit:pdo2:' etiketleri
                    tags = tags + [t for t in prev_ogr.get("sk", {}).get(h, {}).get(str(donem), []) if t.startswith("teyit:pdo2:") and t not in tags]
                if donem in telafi_eski:  # PDÖ telafi listesi bu sefer okunamadı: önceki telafi etiketleri
                    tags = tags + [t for t in prev_ogr.get("sk", {}).get(h, {}).get(str(donem), []) if t.startswith(pdo_telafi.ETIKET) and t not in tags]
                sk.setdefault(h, {})[str(donem)] = tags
            if donem == 2 and eski_pdo.get(2):   # yalnız PDÖ listesinde olanlar da önceki yayından taşınır
                for h, recs in prev_ogr.get("sk", {}).items():
                    if "kismi" in recs.get("2", []) and "2" not in sk.get(h, {}):
                        sk.setdefault(h, {})["2"] = recs["2"]
        else:  # bu dönem yeniden derlenemedi: önceki dizindeki kayıtları taşı
            for h, recs in prev_ogr.get("sk", {}).items():
                if str(donem) in recs:
                    sk.setdefault(h, {})[str(donem)] = recs[str(donem)]
    ogr = {"v": 1, "kdf": kdf, "sk": sk, "built": now.strftime("%Y-%m-%d %H:%M"),
           "donemler": sorted({k for r in sk.values() for k in r}, key=lambda k: (k[0] == "i", int(k[-1])))}
    json.dump(ogr, open(os.path.join(a.out, "ogr.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(json.dumps({"donemler": report, "ogr": len(sk)}, ensure_ascii=False))
    rapor.sort(key=lambda r: sira(r["donem"]))
    if a.rapor:
        json.dump({"donemler": rapor}, open(a.rapor, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    if failed:
        print("HATA: şu dönemler güncellenemedi, önceki hâlleri korundu: " + ", ".join(map(ad, failed)))
        sys.exit(2)


if __name__ == "__main__":
    main()
