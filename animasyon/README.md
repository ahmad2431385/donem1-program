# Animasyonlar

`canli.js` bu klasörden derlenir; sayfa onu en sonda yükler. Yüklenmezse site aynen çalışır.

```sh
cd animasyon && npm ci && npm run build   # → ../canli.js (depoya konur, yayın sırasında derleme yapılmaz)
```

- `giris.jsx`: hangi bileşenin nereye takıldığı (selamlama, sınava kalan gün, giriş ekranının arka planı, onay ve
  bildirim kıvılcımı); kartların sırayla gelişi ve küçük vurgular da burada
- `react-bits/`: [React Bits](https://reactbits.dev) bileşenleri, değiştirilmeden. Lisans: MIT + Commons Clause
  (`react-bits/LICENSE.md`): uygulamanın parçası olarak kullanılabilir, bileşenler tek başına satılamaz ya da dağıtılamaz.
- React yerine daha küçük olan Preact kullanılır.

Sayfa geçişleri, gün değişimi ve pencere açılışı düz CSS'tir (`index.html`, "hareket" bölümü).
Cihazda "hareketi azalt" açıksa bu animasyonlar çalışmaz.
