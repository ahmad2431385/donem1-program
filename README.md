# Programım · İstanbul Tıp

İstanbul Tıp Fakültesi Dönem 1–6 Türkçe öğrencileri için kişisel ders programı, sınav ve not hesaplama sayfası.

**Adres:** https://ahmad2431385.github.io/donem1-program/ (GitHub Pages, bu depodan otomatik yayınlanır) Öğrenci numarasını giren öğrenci kendi dönemine ve gruplarına göre amfi derslerini, uygulamalarını, rotasyonlarını ve sınavlarını görür. Yemek menüsü, ezan vakitleri, hava durumu ve yerleşke haritası da sayfadadır.

**Resmi değildir.** Veriler fakültenin yayımladığı programlardan günde 24 kez (saatte bir) otomatik kontrol edilip işlenir. Şüphede kalınca asıl programlara bakın.

- `index.html` – sayfa
- `data.json` – Dönem 1 program verisi; `d2.json` … `d5.json` – Dönem 2–5; `ogr.json` – giriş dizini (öğrenci numaraları yalnızca tek yönlü karma olarak bulunur, isim yoktur)
- `desc.json` – ders açıklamaları
- `tools/build.py` – Dönem 1 kaynaklarından `data.json` üreten betik; `tools/multi/` – Dönem 2–5 derleyicileri

**Tanıtım ve giriş sayfası:** Giriş yapmamış ziyaretçi `tanitim/` sayfasını görür; giriş oradan yapılır (eski giriş ekranı yedek olarak `/?giris`). "Hemsefer'i keşfet" sitenin kendisini `ornek/` klasöründeki sabit örnek veriyle açar.

**Odak sayacı:** Programın "Sayaç" sekmesinde (kodu `sayac/` klasöründe).
