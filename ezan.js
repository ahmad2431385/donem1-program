/* Hemsefer · Ezan Vakti
   Ayrı modül (yemek.js gibi). Namaz vakitleri ve hicri tarih Diyanet'ten: ezan.json (tools/ezan_guncelle.py).
   Gerçek gün doğumu ve batımı burada hesaplanır; Diyanet'in "astronomik" saatleriyle dakikası dakikasına aynıdır. */
(() => {
  "use strict";
  const $ = id => document.getElementById(id);
  const view = $("ezanView");
  if (!view) return;
  const AD = ["İmsak","Güneş","Öğle","İkindi","Akşam","Yatsı"], IMSAK = 0, AKSAM = 4, HICRI = 6;
  const GUN = 864e5, TR = 3*36e5;   // Türkiye bütün yıl UTC+3
  const ILK = 7, HEPSI = 30;
  const esc = v => String(v ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
  const ekle = (d, n) => new Date(Date.parse(d+"T12:00:00Z")+n*GUN).toISOString().slice(0,10);
  const fark = (a, b) => Math.round((Date.parse(b+"T12:00:00Z")-Date.parse(a+"T12:00:00Z"))/GUN);
  const tarih = (d, o) => new Intl.DateTimeFormat("tr-TR", {timeZone:"UTC", ...o}).format(new Date(d+"T12:00:00Z"));
  const UZUN = {day:"numeric", month:"long", year:"numeric", weekday:"long"};
  const sn = s => (+s.slice(0,2))*3600 + (+s.slice(3,5))*60;
  const iki = n => String(n).padStart(2,"0");
  const simdi = () => { const t = new Date(Date.now()+TR); return {d:t.toISOString().slice(0,10), s:t.getUTCHours()*3600+t.getUTCMinutes()*60+t.getUTCSeconds()}; };
  const saat = s => iki(Math.floor(s/3600))+":"+iki(Math.floor(s%3600/60))+":"+iki(s%60);
  const sozle = dk => { const h = Math.floor(dk/60), m = dk%60; return h ? h+" sa"+(m ? " "+m+" dk" : "") : m+" dk"; };
  let G = null, hata = false, acik = false;
  const vakit = d => G && G[d] || null;
  const ramazan = d => / Ramazan /.test(vakit(d)?.[HICRI] || "");

  // Sıradaki vakit; yatsıdan sonra ertesi günün imsakı. once: bir önceki vaktin saati (ilerleme çubuğu için)
  function siradaki(n) {
    const v = vakit(n.d); if (!v) return null;
    const i = AD.findIndex((_, k) => sn(v[k]) > n.s);
    if (i >= 0) return {i, ad:AD[i], saat:v[i], yarin:false, kalan:sn(v[i])-n.s, once:i ? sn(v[i-1]) : sn((vakit(ekle(n.d,-1))||v)[5])-86400, bitis:sn(v[i])};
    const y = vakit(ekle(n.d,1)); if (!y) return null;
    return {i:0, ad:AD[0], saat:y[0], yarin:true, kalan:sn(y[0])+86400-n.s, once:sn(v[5]), bitis:sn(y[0])+86400};
  }
  const ek = (x, n) => ramazan(x.yarin ? ekle(n.d,1) : n.d) ? (x.i === AKSAM ? "iftar" : x.i === IMSAK ? "sahur biter" : "") : "";

  /* ---------- ana ekran kartı ---------- */
  function kartIci() {
    const n = simdi(), x = siradaki(n);
    if (!x) return '<span class="ez-buyuk">–</span><p>'+(G || hata ? "Ezan vakitleri şu anda yüklenemiyor." : "Ezan vakitleri yükleniyor…")+'</p>';
    const e = ek(x, n), k = suKerahat(n), dk = Math.floor((x.bitis - Math.floor(n.s/60)*60)/60);
    return '<span class="ez-ad">'+x.ad+(e ? ' <small>'+e+'</small>' : x.yarin ? ' <small>yarın</small>' : "")+'</span><span class="ez-buyuk">'+x.saat+'</span><p>'+sozle(dk)+' kaldı</p>'+
      (k ? '<span class="ez-kerahat">Kerahat vakti · '+sozle(k[2]-Math.floor(n.s/60))+'</span>' : "");
  }
  function homeCard() {
    return '<button type="button" class="hm-card hm-ezan" data-ezan-go><span class="ez-gizli">Sıradaki vakit</span>'+
      '<span class="ez-kart" data-ezan-kart>'+kartIci()+'</span><span class="hm-serit"><span class="hm-git">Vakitler<i aria-hidden="true">›</i></span></span></button>';
  }

  /* ---------- güneş: gerçek doğuş ve batış (İstanbul Tıp, Çapa) ---------- */
  function gunes(d) {
    const R = Math.PI/180, lat = 41.0186*R, boy = 28.9497;
    const n = Date.parse(d+"T12:00:00Z")/GUN+2440587.5-2451545-boy/360;
    const M = (357.5291+.98560028*n)%360, L = ((M+1.9148*Math.sin(M*R)+.02*Math.sin(2*M*R)+.0003*Math.sin(3*M*R)+282.9372)%360)*R;
    const oglen = n+.0053*Math.sin(M*R)-.0069*Math.sin(2*L), e = Math.asin(Math.sin(L)*Math.sin(23.44*R));
    const w = Math.acos((Math.sin(-.833*R)-Math.sin(lat)*Math.sin(e))/(Math.cos(lat)*Math.cos(e)))/R/360;
    const dk = t => { const x = new Date(Math.round(((t+2451545-2440587.5)*GUN+TR)/6e4)*6e4); return x.getUTCHours()*60+x.getUTCMinutes(); };
    return [dk(oglen-w), dk(oglen+w)];
  }
  const ss = dk => iki(Math.floor(dk/60))+":"+iki(dk%60);
  // Kerahat vakitleri: Diyanet hazır saat vermez, süre verir (Din İşleri Yüksek Kurulu fetvası, KERAHAT_URL): güneş doğduktan
  // 40-50 dk sonrasına kadar; öğleye yaklaşık 10 dk kala; güneşin batmasına 40-50 dk kala, akşam vaktine kadar.
  // İhtiyatlı olan alınır: 50 dk, gerçek doğuş ve batıştan sayılır; Diyanet'in Güneş saatinde başlar, Akşam saatinde biter.
  const KERAHAT_URL = "https://kurul.diyanet.gov.tr/tr/fetva/mekruh-vakitler-hangileridir-hangi-vakitlerde-kaza-ve-hangi/0193c42d-52b7-7186-d5b4-f1d3c950ad73";
  const kerahat = (v, a, b) => { const d = i => sn(v[i])/60; return [["Güneş doğarken", d(1), a+50], ["Güneş tepedeyken", d(2)-10, d(2)], ["Güneş batarken", b-50, d(AKSAM)]]; };
  function suKerahat(n) { // şu an süren kerahat vakti (yoksa undefined)
    const v = vakit(n.d), dk = n.s/60; return v && kerahat(v, ...gunes(n.d)).find(k => dk >= k[1] && dk < k[2]);
  }
  function gunesHTML(n) {
    const [a, b] = gunes(n.d), dk = n.s/60, o = (dk-a)/(b-a), gunduz = o >= 0 && o <= 1, K = kerahat(vakit(n.d), a, b);
    const nokta = t => { const u = Math.PI*(Math.max(a, Math.min(b, t))-a)/(b-a); return [(150-130*Math.cos(u)).toFixed(1), (96-84*Math.sin(u)).toFixed(1)]; };
    const parca = ([, f, t]) => '<path class="kerahat" d="M'+Array.from({length:17}, (_, i) => nokta(f+(t-f)*i/16).join(" ")).join("L")+'"/>';
    const aralik = ([, f, t]) => ss(f)+"–"+ss(t), [x, y] = nokta(dk);
    const su = suKerahat(n), son = K.find(k => k[1] > dk), yarin = vakit(ekle(n.d,1));
    const durum = su ? "Şu an kerahat vakti · "+sozle(su[2]-Math.floor(dk))+" sonra bitiyor"
      : "Şu an kerahat vakti değil"+(son ? " · sıradaki "+ss(son[1]) : yarin ? " · sıradaki yarın "+yarin[1] : "");
    return '<section class="card ez-bolum"><h3>Güneş ve kerahat vakitleri</h3><div class="ez-yay"><svg viewBox="0 -12 300 116" aria-hidden="true">'+
      '<path class="yol" d="M20 96A130 84 0 0 1 280 96"/>'+(gunduz ? '<path class="gecen" pathLength="100" d="M20 96A130 84 0 0 1 280 96" stroke-dasharray="'+(o*100).toFixed(1)+' 100"/>' : "")+
      '<path class="ufuk" d="M4 96H296"/>'+K.map(parca).join("")+
      '<text x="36" y="84">'+aralik(K[0])+'</text><text x="150" y="1" text-anchor="middle">'+aralik(K[1])+'</text><text x="264" y="84" text-anchor="end">'+aralik(K[2])+'</text>'+
      (gunduz ? '<circle class="gunes" cx="'+x+'" cy="'+y+'" r="8"/>' : "")+'</svg>'+
      '<div class="ez-orta"><b>'+sozle(b-a)+'</b><span>gündüz süresi</span></div></div>'+
      '<ul class="ez-gizli">'+K.map(k => '<li>Kerahat, '+k[0].toLocaleLowerCase("tr")+': '+aralik(k)+'</li>').join("")+'</ul>'+
      '<div class="ez-uclar"><span><small>Gün doğumu</small><b>'+ss(a)+'</b></span><span><small>Gün batımı</small><b>'+ss(b)+'</b></span></div>'+
      '<p class="ez-durum'+(su ? " icinde" : "")+'">'+durum+'</p>'+
      '<p class="ez-not">Süreler <a href="'+KERAHAT_URL+'" target="_blank" rel="noopener">Diyanet’in fetvasına</a> göredir (yaklaşık 40-50 dakika; burada 50 alındı), saatleri Hemsefer hesaplar. Güneş batarken yalnız o günün ikindi farzı kılınabilir.</p></section>';
  }

  /* ---------- Ramazan ---------- */
  function ramazanHTML(n) {
    const bas = '<section class="card ez-bolum ez-ramazan"><h3>Ramazan</h3>', son = '</section>', v = vakit(n.d);
    const sayac = (ad, hedef) => '<p class="ez-alt">'+ad+'</p><b class="ez-dev" data-ezan-hedef="'+hedef+'">'+saat(Math.max(0, hedef-n.s))+'</b>';
    if (ramazan(n.d)) {
      const kac = '<p>Ramazan’ın '+parseInt(v[HICRI])+'. günü · imsak '+v[0]+' · iftar '+v[AKSAM]+'</p>', y = ekle(n.d,1);
      if (n.s < sn(v[0])) return bas+sayac("Sahurun bitmesine", sn(v[0]))+kac+son;
      if (n.s < sn(v[AKSAM])) return bas+sayac("İftara", sn(v[AKSAM]))+kac+son;
      if (ramazan(y)) return bas+sayac("Sahurun bitmesine", sn(vakit(y)[0])+86400)+kac+son;
      return bas+'<p class="ez-alt">Yarın</p><b class="ez-dev">Ramazan Bayramı</b><p>'+tarih(y, UZUN)+'</p>'+son;
    }
    const gunler = Object.keys(G).sort();
    let ilk = gunler.find(d => d > n.d && /^1 Ramazan /.test(G[d][HICRI])), kesin = !!ilk;
    if (!ilk) { // Diyanet gelecek yılın takvimini yayımlayana kadar: önceki Ramazan'ın başı + 354 gün
      const onceki = gunler.filter(d => /^1 Ramazan /.test(G[d][HICRI])).pop();
      if (!onceki || ekle(onceki,354) <= n.d) return "";
      ilk = ekle(onceki,354);
    }
    const kalan = fark(n.d, ilk), r = vakit(ilk), bayram = /^[123] Şevval /.test(v[HICRI]) ? '<p>Bugün Ramazan Bayramı’nın '+parseInt(v[HICRI])+'. günü.</p>' : "";
    return bas+bayram+'<p class="ez-alt">'+(kesin ? "İlk oruca" : "Gelecek Ramazan’a yaklaşık")+'</p><b class="ez-dev">'+kalan+'<small> gün</small></b>'+
      (kesin ? '<p>İlk oruç <b>'+tarih(ilk, UZUN)+'</b>. İlk sahur '+tarih(ekle(ilk,-1), {day:"numeric",month:"long"})+' gününü '+tarih(ilk, {day:"numeric",month:"long"})+' gününe bağlayan gece.</p>'+
        '<p>İlk gün imsak '+r[0]+' · iftar '+r[AKSAM]+'</p>'
        : '<p>Tahminî başlangıç '+tarih(ilk, {day:"numeric",month:"long",year:"numeric"})+'. Kesin tarih, Diyanet yeni yılın takvimini yayımlayınca görünür.</p>')+son;
  }

  /* ---------- 30 günlük tablo ---------- */
  function tabloHTML(n) {
    let s = "";
    for (let i = 0; i < (acik ? HEPSI : ILK); i++) {
      const d = ekle(n.d, i), v = vakit(d); if (!v) break;
      s += '<tr'+(i ? "" : ' class="bugun"')+'><th scope="row">'+(i ? tarih(d, {day:"numeric",month:"short"})+' <small>'+tarih(d, {weekday:"short"})+'</small>' : "Bugün")+'</th>'+v.slice(0,6).map(t => '<td>'+t+'</td>').join("")+'</tr>';
    }
    return '<section class="card ez-bolum"><h3>Önümüzdeki '+(acik ? HEPSI : ILK)+' gün</h3><table class="ez-tablo"><thead><tr><th scope="col"><span class="ez-gizli">Tarih</span></th>'+
      AD.map(a => '<th scope="col">'+a+'</th>').join("")+'</tr></thead><tbody>'+s+'</tbody></table>'+
      '<button type="button" class="ym-meal-link" data-ezan-hepsi aria-expanded="'+acik+'">'+(acik ? "Daha az göster" : HEPSI+" günün tamamını göster")+'</button></section>';
  }

  let cizilen = "";
  function render() {
    if (document.body.dataset.route !== "ezan") return;
    const n = simdi(), x = siradaki(n), v = vakit(n.d);
    const bas = '<header class="ym-intro"><h2>Ezan Vakti</h2><p>İstanbul · '+esc(tarih(n.d, UZUN))+(v ? " · "+esc(v[HICRI]) : "")+'</p></header>';
    cizilen = n.d+Math.floor(n.s/60);
    if (!x) { view.innerHTML = bas+'<section class="card ez-bolum"><p>'+(G || hata ? "Ezan vakitleri şu anda yüklenemiyor. İnternet bağlantını kontrol edip sayfayı yenile." : "Ezan vakitleri yükleniyor…")+'</p></section>'; return; }
    const e = ek(x, n);
    view.innerHTML = bas+
      '<section class="card ez-sira"><p class="ez-alt">Sıradaki vakit'+(x.yarin ? " · yarın" : "")+'</p><div class="ez-satir"><b>'+x.ad+(e ? ' <small>'+e+'</small>' : "")+'</b><b>'+x.saat+'</b></div>'+
      '<div class="ez-cubuk" aria-hidden="true"><i style="width:'+((86400+n.s-x.once)%86400/(x.bitis-x.once)*100).toFixed(1)+'%"></i></div>'+
      '<p class="ez-kalan"><b data-ezan-hedef="'+x.bitis+'">'+saat(x.kalan)+'</b> kaldı</p></section>'+
      '<ul class="ez-vakitler" aria-label="Bugünün vakitleri">'+AD.map((a, i) => { const siradaMi = !x.yarin && i === x.i;
        return '<li class="'+(siradaMi ? "sira" : sn(v[i]) <= n.s ? "gecti" : "")+'"'+(siradaMi ? ' aria-current="true"' : "")+'><span>'+a+'</span><b>'+v[i]+'</b></li>'; }).join("")+'</ul>'+
      ramazanHTML(n)+gunesHTML(n)+tabloHTML(n)+
      '<section class="ym-sources" aria-label="Kaynak"><a href="https://namazvakitleri.diyanet.gov.tr/tr-TR/9541/istanbul-icin-namaz-vakti" target="_blank" rel="noopener">Kaynak: Diyanet İşleri Başkanlığı, İstanbul namaz vakitleri ↗</a></section>';
  }

  // Saniyede bir: geri sayımlar; dakika değişince sayfa yeniden çizilir (sıradaki vakit, güneşin yeri, gün)
  setInterval(() => {
    if (document.hidden) return;
    if (document.body.dataset.route === "ezan") {
      const n = simdi();
      if (cizilen !== n.d+Math.floor(n.s/60)) return render();
      view.querySelectorAll("[data-ezan-hedef]").forEach(b => { b.textContent = saat(Math.max(0, +b.dataset.ezanHedef-n.s)); });
    } else if (document.body.dataset.route === "ana") kartYenile();
  }, 1000);
  function kartYenile() {
    const k = document.querySelector("[data-ezan-kart]"); if (!k) return;
    const yeni = kartIci(); if (k.dataset.son !== yeni) { k.innerHTML = yeni; k.dataset.son = yeni; }
  }
  view.addEventListener("click", e => { if (e.target.closest("[data-ezan-hepsi]")) { acik = !acik; render(); view.querySelector("[data-ezan-hepsi]")?.focus({preventScroll:true}); } });
  document.addEventListener("click", e => { if (e.target.closest("[data-ezan-go]") && location.hash !== "#ezan") location.hash = "#ezan"; });
  window.addEventListener("hm-route", render);
  window.EzanUI = {homeCard, render};

  // Vakitler yılda bir değişir: dosya açılışta bir kez, uygulama açık kaldıysa günde bir yeniden alınır.
  let son = "", aliniyor = false;
  async function yukle() {
    const d = simdi().d;
    if (aliniyor || son === d) return;
    aliniyor = true;
    try {
      const r = await fetch("./ezan.json?g="+d, {headers:{Accept:"application/json"}});
      if (!r.ok) throw new Error("ezan.json: "+r.status);
      const j = await r.json();
      if (j?.surum !== 1 || !j.gunler) throw new Error("ezan.json biçimi geçersiz");
      G = j.gunler; son = d; hata = false;
    } catch (e) { hata = !G; }
    aliniyor = false;
    kartYenile(); render();
  }
  for (const o of ["pageshow","focus","online"]) window.addEventListener(o, yukle);
  document.addEventListener("visibilitychange", () => { if (!document.hidden) yukle(); });
  yukle();
})();
