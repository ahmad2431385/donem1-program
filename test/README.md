# Testler ve denetimler

Amaç: fakültenin dosyalarındaki her bilginin (öğrencinin grubu, dersi, saati, salonu, sınav tarihi) siteye doğru
yansıdığını, derleyicinin ve sayfanın kodundan **bağımsız** bir yoldan göstermek. Denetimler kaynağı kendileri okur;
derleyicinin fonksiyonlarını kullanmaz. Hiçbiri öğrenci numarası ya da adı yazmaz (yalnız sayılar ve numaranın son
3 hanesi).

## Her zaman çalışanlar

| Dosya | Ne yapar | Nerede çalışır |
|---|---|---|
| `test/test_ayristirici.py` | Tarih, saat, grup, numara ve amfi okuyucularının birim testleri (fakülte dosyalarında görülmüş yazımlarla). `test_egitim_yili_suresi` 31 Temmuz 2027'den sonra bilerek başarısız olur: yeni eğitim yılına geçilmesi gerektiğini hatırlatır. | `python3 -m pytest test/ -q` (kod değişikliğinden önce) |
| `test/sinav_tablosu.mjs` | Sınav·Not'taki elle yazılmış Dönem 1–3 sınav tarihlerini (`SD_TR`, `SD_EN`) derlenen programın sınav günleriyle karşılaştırır. | Her tam güncellemede (guncelle.yml → uyuşmazlık e-postayla bildirilir) |

## Elle çalıştırılanlar (tarayıcı ya da kaynak dosyalar gerekir)

| Dosya | Ne yapar |
|---|---|
| `test/arayuz_dokum.mjs` | Sayfayı gerçek tarayıcıda açar, ogr.json'daki her farklı öğrenci kaydıyla (sahte numarayla) giriş yapar ve öğrencinin bütün yıl boyunca gördüğü günleri, yaklaşan sınavları ve Sınav·Not verisini JSON'a yazar. Diğer denetimlerin girdisidir; iki dökümün farkı bir kod değişikliğinin neyi değiştirdiğini gösterir. |
| `test/ana_ekran.mjs` | Ana ekrandaki "Şu an / Sıradaki / Ardından" kartını her kayıt için her dersin başladığı ve bittiği dakikada (ve bir dakika öncesinde) kontrol eder. |
| `test/aksam.mjs` | 18.00 kuralını her dönemden bir kayıtla denetler: 18.00'den sonra öğle yemeği kartı, günün dersleri, Program sekmesi ve "Programın tamamı" sonraki günü gösterir. Ana ekran kartlarının sırasının her dönemde aynı olduğuna da bakar. |
| `test/vegan.mjs` | Vegan menü düğmesini uydurma menüyle denetler: kart ve Yemek Takvimi ortak seçimi gösterir, seçim hatırlanır, vegan verisi yoksa düğme çıkmaz. |
| `test/ezan.mjs` | Ezan kartı ve sekmesi: sıradaki vakit, geri sayım, Ramazan kutusu, 30 günlük tablo, gün dönümü. `--resim <klasör>` telefon görüntülerini kaydeder. |
| `test/kaydirma.mjs` | Başka sayfadan dönünce ana ekranın kalınan yerden, site yeni açılınca baştan açıldığını telefon ve bilgisayar boyutunda denetler. |
| `test/hareket.mjs` | Telefonda kaydırma hareketleri (sağ kenardan menü, sol kenardan ana ekran) ve "yukarı çık" düğmesi; dikey kaydırma, yana kayan liste ve giriş sayfası hareketleri tetiklemez. `--resim <klasör>` görüntüleri kaydeder. |
| `test/rehber.mjs` | Yenilikler rehberi (rehber.js): öneri, adımların sırası, ışığın doğru yeri göstermesi, vegan/amfi denemesi, kaydırarak ilerleme, Dönem 6 ve bilgisayar. `--resim <klasör>` görüntüleri kaydeder. |
| `tools/denetim/ogrenci_grup.py` | Bütün öğrenci listeleri ve PDÖ listeleri → ogr.json: her numaranın kaydı var mı, grupları kaynaktakiyle aynı mı. |
| `tools/denetim/ders_satir.py` | Satır satır ders programları (D1, D2, D3 A/B, İ1–İ3) ↔ derlenen dersler, iki yönlü. Tarihi okunamayan, saati eksik ya da ters yazılmış satırları da listeler. |
| `tools/denetim/izgara.py` | Dönem 4–5 (Türkçe, İngilizce) haftalık grup ızgaralarının her hücresi → o hücrenin grubundaki her öğrencinin arayüzde gördüğü satır. |
| `tools/denetim/amfi_kapsam.py` | Haftalık amfi programının döneme ait her hücresi → en az bir öğrencide o salon görünüyor mu; salonu boş kalan dersler için aynı saatte aday amfi satırı var mı. |

## Tam doğrulama (yaklaşık 5 dakika)

Kaynak dosyalar öğrenci listesi içerdiği için depoya konmaz; denetimden sonra silinmelidir.

```sh
# 1) kaynakları indir (Google Drive erişimi gerekir)
mkdir -p /tmp/k && tools/fetch.sh /tmp/k/data && python3 tools/kaynaklar.py indir --out /tmp/k/cache
# 2) derle (derleme deterministiktir: depodaki JSON'larla aynı çıkmalı)
tools/update.sh /tmp/k/data data.json /tmp/k/out/data.json
python3 tools/multi/build_all.py --d1 /tmp/k/out/data.json --prev . --out /tmp/k/out --cache /tmp/k/cache
# 3) denetimler
python3 tools/denetim/ogrenci_grup.py --kaynak /tmp/k --ogr /tmp/k/out/ogr.json
python3 tools/denetim/ders_satir.py --kaynak /tmp/k --cikti /tmp/k/out
node test/arayuz_dokum.mjs --site . --out /tmp/arayuz.json --bugun $(date +%F)
python3 tools/denetim/izgara.py --kaynak /tmp/k --dokum /tmp/arayuz.json
python3 tools/denetim/amfi_kapsam.py --amfi /tmp/k/cache/amfi.json --dokum /tmp/arayuz.json
node test/ana_ekran.mjs --site .
node test/aksam.mjs --site .
node test/vegan.mjs
node test/ezan.mjs --site .
node test/kaydirma.mjs --site .
node test/hareket.mjs --site .
node test/rehber.mjs --site .
node test/sinav_tablosu.mjs --site . --veri .
# 4) temizlik
rm -rf /tmp/k /tmp/arayuz.json
```

Çıkış kodu 0: fark yok. 1: fark var (ayrıntısı çıktıda). Kaynaktaki bilinen yazım tuhaflıkları (ör. Dönem 5 "5D"
sayfasında "B" yazılmış satırlar, saati yazılmamış satırlar) denetimlerde hesaba katılmıştır.
