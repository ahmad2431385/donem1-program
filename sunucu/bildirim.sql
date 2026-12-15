-- Hata bildir / öneride bulun formu: D1 veritabanı "hemsefer-bildirim" (Pages bağlaması: BILDIRIM)
CREATE TABLE IF NOT EXISTS bildirim (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  zaman TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')),
  tur TEXT NOT NULL,          -- hata | oneri | diger
  konu TEXT NOT NULL,
  baslik TEXT NOT NULL,
  metin TEXT NOT NULL,
  ad TEXT, donem TEXT, numara TEXT, ulasim TEXT,   -- isteğe bağlı kişi bilgileri
  baglam TEXT,                -- otomatik eklenen bilgiler (JSON: sayfa, cihaz, ekran, tema…)
  ip_karma TEXT,              -- yalnız gönderim sınırı için; IP'nin kendisi saklanmaz
  durum TEXT NOT NULL DEFAULT 'yeni',              -- yeni | okundu | cozuldu
  posta TEXT                  -- e-posta gönderimi: gonderildi | hata: …
);
CREATE INDEX IF NOT EXISTS bildirim_zaman ON bildirim(zaman);
CREATE INDEX IF NOT EXISTS bildirim_ip ON bildirim(ip_karma, zaman);
CREATE TABLE IF NOT EXISTS gorsel (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  bildirim_id INTEGER NOT NULL REFERENCES bildirim(id) ON DELETE CASCADE,
  tip TEXT NOT NULL,
  veri BLOB NOT NULL
);
CREATE INDEX IF NOT EXISTS gorsel_bildirim ON gorsel(bildirim_id);

-- hatalı giriş ve şifre denemeleri (sunucu/sinir.js; tablo yoksa kendiliğinden oluşur)
CREATE TABLE IF NOT EXISTS deneme (anahtar TEXT PRIMARY KEY, bas INTEGER NOT NULL, n INTEGER NOT NULL);
