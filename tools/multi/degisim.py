"""Değişim bekçisi: yeni derlenen dönem verisi yayındaki hâliyle karşılaştırılır; ani ve büyük bir kayıp varsa yayın tutulur.

Alt sınır kontrolleri (ör. "en az 900 ders") kaynağın büyük kısmı kaybolunca devreye girer; bekçi daha küçük ama yine de
olağan dışı kayıpları yakalar (kaynaktan bir haftanın silinmesi, salon sütununun boş gelmesi, öğrenci listesinin yarım
gelmesi gibi). Karşılaştırma aynı "bugün"e göre yapılır (geçmiş günler sayılmaz, zamanın geçmesi kayıp sayılmaz);
yeni eklenen dersler sorun değildir.

  tut  : yayın tutulur, dönemin önceki hâli kalır, sorun bildirilir. Kaynakta gerçekten böyle bir değişiklik varsa
         "Program verisini güncelle" iş akışı "değişimi onayla" alanına dönem yazılarak (ör. 2, i3, 1) bir kez çalıştırılır.
  uyar : yayınlanır, bir kez haber verilir.

Komut satırı (Dönem 1, tools/update.sh): python3 tools/multi/degisim.py ONCEKI.json YENI.json [--donem 1]
  çıkış kodu 0: olağan · 3: uyarı · 4: tut (onaylanmadıysa)
"""
import datetime as dt
import json
import os
import sys

# (kayıp oranı, en az kayıp sayısı): tut / uyar
ESIK = {
    "ders": ((0.10, 30), (0.03, 15)),
    "uygulama": ((0.25, 20), (0.08, 10)),
    "pdo": ((0.30, 6), (0.10, 3)),
    "staj": ((0.10, 10), (0.03, 4)),
    "ogrenci": ((0.10, 15), (0.03, 5)),
    "salon": ((0.20, 30), (0.05, 15)),
    "hoca": ((0.30, 30), (0.08, 15)),
}
AD = {"ders": "gelecek ders", "uygulama": "gelecek uygulama", "pdo": "gelecek PDÖ oturumu", "staj": "gelecek staj",
      "ogrenci": "öğrenci kaydı", "salon": "salon bilgisi", "hoca": "öğretim üyesi bilgisi"}


def bugun():
    return dt.datetime.now(dt.timezone(dt.timedelta(hours=3))).date().isoformat()


def _anahtar(e):
    return (e.get("d"), e.get("s"), e.get("t") or e.get("n"))


def ozet(D, gun):
    """Bugünden sonrası için sayılar ve ders anahtarları"""
    ev = [e for e in D.get("events") or [] if (e.get("d") or "") >= gun]
    uy = [u for u in D.get("uyg") or [] if (u.get("d") or "") >= gun]
    pdo = sum(1 for g in (D.get("pdoGroups") or {}).values() for x in g.get("ses") or [] if (x.get("d") or "") >= gun)
    staj = sum(1 for L in (D.get("rot") or {}).values() for x in L if (x.get("e") or "") >= gun)
    return {"ders": len(ev), "uygulama": len(uy), "pdo": pdo, "staj": staj, "_ev": {_anahtar(e): e for e in ev}}


def degerlendir(once, sonra, gun=None, ogrenci=None):
    """-> (seviye: None | 'uyar' | 'tut', [ileti], {sayılar}); ogrenci: (önceki, yeni) öğrenci sayısı"""
    gun = gun or bugun()
    a, b = ozet(once, gun), ozet(sonra, gun)
    kayip = {k: (a[k], b[k]) for k in ("ders", "uygulama", "pdo", "staj")}
    if ogrenci:
        kayip["ogrenci"] = ogrenci
    # aynı ders (gün, saat, ad) her iki hâlde de varsa: salon/öğretim üyesi boşaldı mı?
    ortak = [(a["_ev"][k], b["_ev"][k]) for k in a["_ev"].keys() & b["_ev"].keys()]
    for alan, ad in (("y", "salon"), ("h", "hoca")):
        dolu = [x for x in ortak if (x[0].get(alan) or "").strip()]
        bos = sum(1 for x in dolu if not (x[1].get(alan) or "").strip())
        kayip[ad] = (len(dolu), len(dolu) - bos)
    seviye, ileti = None, []
    for k, (eski, yeni) in kayip.items():
        fark = eski - yeni
        if eski <= 0 or fark <= 0:
            continue
        (to, ts), (uo, us) = ESIK[k]
        oran = fark / eski
        if oran >= to and fark >= ts:
            s = "tut"
        elif oran >= uo and fark >= us:
            s = "uyar"
        else:
            continue
        seviye = "tut" if s == "tut" or seviye == "tut" else "uyar"
        ileti.append(f"{AD[k]} {eski} → {yeni} (%{round(oran * 100)} azaldı)")
    return seviye, ileti, {k: v for k, v in kayip.items()}


def onaylandi(donem):
    """DEGISIM_ONAY ortam değişkeni: '2,i3', '1' ya da 'hepsi' (iş akışının 'değişimi onayla' alanı)"""
    o = [x.strip().lower() for x in (os.environ.get("DEGISIM_ONAY") or "").replace(" ", ",").split(",") if x.strip()]
    return "hepsi" in o or str(donem).lower() in o


if __name__ == "__main__":
    args = [x for x in sys.argv[1:] if not x.startswith("--")]
    donem = sys.argv[sys.argv.index("--donem") + 1] if "--donem" in sys.argv else "1"
    if len(args) < 2 or not os.path.exists(args[0]):
        print("değişim bekçisi: önceki hâl yok, karşılaştırılmadı")
        sys.exit(0)
    once, sonra = json.load(open(args[0], encoding="utf-8")), json.load(open(args[1], encoding="utf-8"))
    s, ileti, _ = degerlendir(once, sonra, ogrenci=(len(once.get("sk") or []), len(sonra.get("sk") or [])) if "sk" in once else None)
    if s == "tut" and not onaylandi(donem):
        print("DEĞİŞİM BEKÇİSİ: yayın tutuldu: " + "; ".join(ileti))
        sys.exit(4)
    if s:
        print(("DEĞİŞİM BEKÇİSİ: onaylandı, yayınlanıyor: " if s == "tut" else "DEĞİŞİM BEKÇİSİ uyarı: ") + "; ".join(ileti))
        sys.exit(3 if s == "uyar" else 0)
    print("değişim bekçisi: olağan")
    sys.exit(0)
