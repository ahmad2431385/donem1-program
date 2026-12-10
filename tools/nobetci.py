"""Nöbetçi: otomatik güncelleme durdu mu? (cron-job.org'dan bağımsız, GitHub'ın kendi zamanlayıcısıyla çalışır)

Program her gün 07:00–22:30 arası yarım saatte bir, gece 05:00'te kontrol edilir; son kontrol saati canlı sitenin
durum.json dosyasında yazar. Bu süreden çok daha eski kalırsa (gündüz 100 dakika, gece 8 saat) tetikleyici
(cron-job.org) ya da iş akışı durmuş demektir: depoda bir sorun kaydı açılır (GitHub e-posta atar). Güncelleme
yeniden çalışınca kayıt "giderildi" diye kapanır.

Kullanım (iş akışında): python3 tools/nobetci.py         (ortam: GITHUB_TOKEN, GITHUB_REPOSITORY, GITHUB_REPOSITORY_OWNER)
Yerelde deneme:          python3 tools/nobetci.py --yazdir
"""
import datetime as dt
import json
import os
import sys
import urllib.request

TZ = dt.timezone(dt.timedelta(hours=3))
ISARET = "<!-- hemsefer-nobetci -->"


def gh(method, path, body=None):
    req = urllib.request.Request(f"https://api.github.com/repos/{os.environ['GITHUB_REPOSITORY']}{path}", method=method,
                                 data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}", "Accept": "application/vnd.github+json",
                                          "X-GitHub-Api-Version": "2022-11-28", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        t = r.read()
        return json.loads(t) if t else None


def durum():
    """-> (son kontrol, kaç dakika önce, izin verilen dakika, ileti)"""
    now = dt.datetime.now(TZ)
    try:
        d = json.loads(urllib.request.urlopen(urllib.request.Request(
            f"https://hemsefer.com/durum.json?t={int(now.timestamp())}", headers={"User-Agent": "hemsefer-nobetci/1.0"}), timeout=30).read())
        son = dt.datetime.strptime(d["lastCheck"], "%Y-%m-%d %H:%M").replace(tzinfo=TZ)
    except Exception as e:  # noqa: BLE001
        return None, None, None, f"hemsefer.com/durum.json okunamadı ({str(e)[:100]})"
    dk = (now - son).total_seconds() / 60
    sinir = 100 if 7 * 60 + 40 <= now.hour * 60 + now.minute <= 23 * 60 else 8 * 60
    return son, round(dk), sinir, None


def main():
    son, dk, sinir, hata = durum()
    sorun = hata or (f"Son kontrol {son:%d.%m.%Y %H:%M}, yani {dk} dakika önce (en çok {sinir} dakika beklenir)." if dk > sinir else None)
    zaman = dt.datetime.now(TZ).strftime("%d.%m.%Y %H:%M")
    print("Nöbetçi:", sorun or f"güncelleme çalışıyor (son kontrol {dk} dakika önce).")
    if "--yazdir" in sys.argv:
        return 0
    sahip = os.environ.get("GITHUB_REPOSITORY_OWNER", "")
    acik = [i for i in gh("GET", "/issues?state=open&per_page=100") or [] if "pull_request" not in i and ISARET in (i.get("body") or "")]
    if sorun and not acik:
        gh("POST", "/issues", {"title": "Hemsefer: otomatik güncelleme durmuş olabilir",
                               "body": f"@{sahip} {sorun}\n\nProgram fakültenin dosyalarından otomatik güncellenmiyor olabilir. Bakılacak yerler: "
                                       "cron-job.org'daki görev (çalışıyor mu, GitHub belirteci geçerli mi), GitHub Actions'taki "
                                       "\"Program verisini güncelle\" iş akışının son çalışmaları.\n\n" + ISARET + f"\n\n_Nöbetçi: {zaman}_"})
        print("sorun kaydı açıldı (e-posta gider)")
    elif not sorun and acik:
        for i in acik:
            gh("POST", f"/issues/{i['number']}/comments", {"body": f"@{sahip} ✅ Giderildi ({zaman}): otomatik güncelleme yeniden çalışıyor "
                                                                    f"(son kontrol {dk} dakika önce)."})
            gh("PATCH", f"/issues/{i['number']}", {"state": "closed", "state_reason": "completed"})
        print("sorun kaydı kapatıldı")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
