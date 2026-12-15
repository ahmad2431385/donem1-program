# Programım · İstanbul Tıp

İstanbul Tıp Fakültesi Dönem 1–6 Türkçe ve İngilizce Tıp öğrencileri için kişisel ders programı, sınav ve not hesaplama sayfası.

**Adres:** https://hemsefer.com (Cloudflare Pages; `main` dalına giren değişiklik testlerden geçerse kendiliğinden yayınlanır). Öğrenci numarasını giren öğrenci kendi dönemine ve gruplarına göre amfi derslerini, uygulamalarını, rotasyonlarını ve sınavlarını görür.

**Resmi değildir.** Veriler fakültenin yayımladığı programlardan günde 33 kez (07:00–22:30 arası yarım saatte bir, gece 05:00'te) otomatik kontrol edilip işlenir. Şüphede kalınca asıl programlara bakın.

- `index.html` – sayfa
- `data.json` – Dönem 1 program verisi; `d2.json` … `d6.json` – Dönem 2–6; `i1.json` … `i6.json` – İngilizce Tıp; `ogr.json` – giriş dizini (öğrenci numaraları yalnızca tek yönlü karma olarak bulunur, isim yoktur)
- `desc.json` – ders açıklamaları
- `tools/build.py` – Dönem 1 kaynaklarından `data.json` üreten betik; `tools/multi/` – Dönem 2–5 derleyicileri

**Odak sayacı:** Programın "Sayaç" sekmesinde (kodu `sayac/` klasöründe).

**Animasyonlar:** `canli.js`, kaynağı `animasyon/` klasöründe.
