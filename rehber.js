/* Hemsefer · Yenilikler rehberi
   Yeni özellikleri gerçek ekranın üstünde adım adım gösterir. Ayrı modül: hiçbir hesaplamaya dokunmaz, yalnız mevcut düğmeleri kullanır.
   Her cihazda en çok iki açılışta önerilir ("Şimdi değil" denirse bir kez daha); başlatılınca bir daha kendiliğinden çıkmaz.
   Kılavuz sayfasındaki "Rehberi başlat" düğmesiyle her zaman açılır.
   Yeni özellikler için: ADIMLAR'ı değiştir, SURUM'u yenile (herkese yeniden önerilir). */
(() => {
  "use strict";
  const SURUM = "2612", SAYI = "rehber_"+SURUM, BU = "rehber_bu", EN_COK = 2, BITTI = 9;
  const $ = id => document.getElementById(id), B = document.body, bul = s => document.querySelector(s);
  const ls = {get(k){ try { return localStorage.getItem(k); } catch(e){ return null; } }, set(k, v){ try { localStorage.setItem(k, v); } catch(e){} }};
  const ss = {get(k){ try { return sessionStorage.getItem(k); } catch(e){ return null; } }, set(k, v){ try { sessionStorage.setItem(k, v); } catch(e){} }};
  const rota = () => B.dataset.route, menuAcik = () => $("drawer").classList.contains("open");
  const dokunmatik = () => navigator.maxTouchPoints > 0 && matchMedia("(any-pointer:coarse)").matches;
  const veganVar = () => !!bul("[data-yemek-vegan]");

  /* yer: adımın sayfası · hedef: gösterilen yer · dene: hedefteki düğme rehber açıkken de çalışır
     hareket: beklenen kaydırma (ac: sağdan sola, kapat ve ana: soldan sağa) · bitti: öğrenci hareketi yapınca doğru olur */
  const ADIMLAR = [
    {yer:"ana", hedef:".hm-lunch", baslik:"Yemek kartı", yazi:"Çapa’nın öğle menüsü burada. Karta dokununca Yemek Takvimi açılır. Saat 18.00’den sonra ve hafta sonu sıradaki öğle yemeği görünür."},
    {yer:"ana", hedef:".hm-lunch [data-yemek-vegan]", varsa:veganVar, dene:true, baslik:"Vegan menü", yazi:"“Vegan”a dokununca kart vegan menüyü gösterir. Yeniden dokununca normal menüye döner."},
    {yer:"yemek", hedef:".ym-calendar", baslik:"Yemek Takvimi", yazi:"Menüsünü görmek istediğin güne dokun, oklarla haftayı değiştir. “Bütün ay” aylık takvimi açar."},
    {yer:"yemek", hedef:".ym-sec", varsa:veganVar, dene:true, baslik:"Normal ya da vegan", yazi:"Yemek Takvimi’nde menüyü buradan değiştirirsin. Seçimin ana ekrandaki kartta da geçerli olur ve hatırlanır."},
    {yer:"yemek", hareket:"ana", varsa:dokunmatik, bitti:() => rota() === "ana", baslik:"Ana ekrana dön", yazi:"Hangi sekmede olursan ol, sol kenardan sağa kaydırınca ana ekrana dönersin.", dene:true},
    {yer:"ana", hedef:".hm-ezan", baslik:"Ezan kartı", yazi:"Sıradaki namaz vakti ve kalan süre. Karta dokununca Ezan Vakti sekmesi açılır."},
    {yer:"ezan", hedef:".ez-gunes", baslik:"Ezan Vakti sekmesi", yazi:"Geri sayım, güneşin yayının içinde. Kırmızı bölümler kerahat vakitleridir. Aşağıda günün bütün vakitleri, Ramazan’a kalan süre ve 30 günlük tablo var."},
    {yer:"program", hedef:"#amfiGizle", varsa:() => !B.classList.contains("d6"), dene:true, once:() => $("amfiTanitKapat").click(), baslik:"Amfi derslerini gizle", yazi:"Anahtarı açınca teorik dersler Program’dan kalkar; uygulama, PDÖ, seçmeli ve sınavların kalır. Kapatınca dersler geri gelir."},
    {yer:"program", hareket:"ac", varsa:dokunmatik, bitti:menuAcik, dene:true, baslik:"Menüyü aç", yazi:"Sağ kenardan sola kaydırınca menü açılır. Bütün bölümler orada."},
    {yer:"program", menu:true, hareket:"kapat", varsa:dokunmatik, bitti:() => !menuAcik(), dene:true, baslik:"Menüyü kapat", yazi:"Menü açıkken sağa kaydırınca kapanır."},
    {yer:"ana", son:true, baslik:"Hepsi bu kadar", yazi:"Bu rehbere istediğin zaman <b>Daha fazla › Kılavuz</b> sayfasından yeniden ulaşabilirsin. Kılavuzda bütün bölümler ayrıntısıyla anlatılıyor."}
  ];
  const DAVET = {davet:true, baslik:"Hemsefer’de yeni neler var?", yazi:"Yeni özellikleri ekranda tek tek gösteren kısa bir rehber hazır."};

  let kok = null, L = [], no = 0, adim = null, hazir = false, saat = 0, gecis = 0, tur = 0, donus = null;
  const git = r => { if (rota() !== r) bul('#drawer [data-go="'+r+'"]').click(); };
  const menu = ac => { if (menuAcik() !== ac) $(ac ? "moreBtn" : "drawerClose").click(); };
  const hedef = () => { const e = adim.hedef && bul(adim.hedef); return e && e.offsetWidth ? e : null; };

  function kur(){
    kok = document.createElement("div"); kok.className = "rh";
    kok.innerHTML = '<div class="rh-isik" hidden></div><div class="rh-parmak" hidden aria-hidden="true"><svg viewBox="0 0 190 56" fill="none" stroke="currentColor" stroke-width="3.5" stroke-linecap="round" stroke-linejoin="round"><path d="M166 28H10M22 14 8 28l14 14"/></svg><i></i></div>'+
      '<div class="rh-ok" hidden></div><section class="rh-kart" role="dialog" aria-modal="true" aria-labelledby="rhBaslik" aria-describedby="rhYazi" tabindex="-1"></section>';
    B.appendChild(kok);
    kok.addEventListener("click", tikla);
    // sayfa rehberin altında kaymaz; kaydırma hareketi yalnız kendi adımında ve doğru kenardan sayfaya ulaşır
    kok.addEventListener("wheel", e => { if (!e.target.closest(".rh-kart")) e.preventDefault(); }, {passive:false});
    kok.addEventListener("touchstart", e => {
      const h = hazir && adim.hareket, sagda = e.touches[0].clientX > innerWidth/2;
      if (!(h === "kapat" || (h === "ac" && sagda) || (h === "ana" && !sagda))) e.stopPropagation();
    }, {passive:true});
    document.addEventListener("keydown", tus, true); addEventListener("scroll", yerlestir, {passive:true}); addEventListener("resize", ortala);
    saat = setInterval(bak, 200);
  }
  function kapat(){
    if (!kok) return;
    clearInterval(saat); clearTimeout(gecis); tur++;
    document.removeEventListener("keydown", tus, true); removeEventListener("scroll", yerlestir); removeEventListener("resize", ortala);
    kok.remove(); kok = null; adim = null; hazir = false;
    if (menuAcik()) menu(false);
    if (donus && donus.isConnected && donus.offsetWidth) donus.focus({preventScroll:true});
  }
  function tus(e){
    if (e.key === "Escape"){ e.preventDefault(); e.stopPropagation(); kapat(); return; }
    if (e.key !== "Tab") return;
    // klavye odağı kartta (ve denenen düğmelerde) döner
    const h = adim.dene && hedef(), D = [...(h ? (h.matches("button") ? [h] : h.querySelectorAll("button")) : []), ...kok.querySelectorAll(".rh-kart button")];
    const i = D.indexOf(document.activeElement); e.preventDefault(); e.stopPropagation();
    D[i < 0 ? (e.shiftKey ? D.length-1 : 0) : (i+(e.shiftKey ? -1 : 1)+D.length)%D.length].focus({preventScroll:true});
  }
  function tikla(e){
    const b = e.target.closest("[data-rh]");
    if (b){
      const y = b.dataset.rh;
      if (y === "basla"){ ls.set(SAYI, String(BITTI)); basla(); }
      else if (y === "ileri") goster(no+1, 1);
      else if (y === "geri") goster(no-1, -1);
      else { if (adim.son) git("ana"); kapat(); }
      return;
    }
    // ışıklı yere dokunuldu: deneme adımında oradaki düğme çalışır, ötekilerde sonraki adıma geçilir
    const h = hazir && hedef(); if (!h || e.target.closest(".rh-kart")) return;
    const r = h.getBoundingClientRect(), x = e.clientX, y = e.clientY;
    if (x < r.left-8 || x > r.right+8 || y < r.top-8 || y > r.bottom+8) return;
    if (!adim.dene) return goster(no+1, 1);
    const d = h.matches("button") ? h : document.elementsFromPoint(x, y).map(n => n.closest("button")).find(n => n && h.contains(n));
    if (d) d.click();
  }

  function ciz(){
    const a = adim, ilk = no === 0;
    const ust = a.davet ? "" : '<div class="rh-ust"><span>'+(no+1)+" / "+L.length+'</span>'+(a.son ? "" : '<button type="button" data-rh="kapat">Rehberi kapat</button>')+'</div>';
    const dene = !a.dene ? "" : '<p class="rh-dene">'+(a.hareket ? "Şimdi sen kaydır." : "Dokunup deneyebilirsin.")+'</p>';
    const liste = !a.davet ? "" : '<ul class="rh-liste"><li><span aria-hidden="true">🍽️</span>Yemek kartı ve vegan menü</li><li><span aria-hidden="true">🕌</span>Ezan kartı ve Ezan Vakti sekmesi</li>'+
      (B.classList.contains("d6") ? "" : '<li><span aria-hidden="true">📅</span>Amfi derslerini gizleme</li>')+(dokunmatik() ? '<li><span aria-hidden="true">👆</span>Kaydırarak menüyü açma ve ana ekrana dönme</li>' : "")+'</ul>';
    const alt = a.davet ? '<button type="button" data-rh="kapat">Şimdi değil</button><button type="button" class="rh-ileri" data-rh="basla">Rehberi başlat</button>'
      : a.son ? '<button type="button" data-rh="geri">Geri</button><button type="button" class="rh-ileri" data-rh="kapat">Bitir</button>'
      : (ilk ? "" : '<button type="button" data-rh="geri">Geri</button>')+'<button type="button" class="rh-ileri" data-rh="ileri">İleri</button>';
    const k = kok.querySelector(".rh-kart");
    k.innerHTML = ust+'<h2 id="rhBaslik">'+a.baslik+'</h2><div id="rhYazi"><p>'+a.yazi+'</p>'+liste+dene+'</div><div class="rh-alt">'+alt+'</div>';
    k.scrollTop = 0; k.classList.remove("gir"); void k.offsetWidth; k.classList.add("gir");
    const p = kok.querySelector(".rh-parmak"); p.hidden = !a.hareket; p.className = "rh-parmak "+(a.hareket === "ac" ? "sola" : "saga");
    kok.querySelector(".rh-isik").classList.toggle("dene", !!a.dene);
    ortala(); k.focus({preventScroll:true});
  }
  // hedef ile kart birlikte ekranın ortasına gelecek kadar kaydırılır
  function ortala(){
    if (!kok || !hazir) return;
    const h = hedef();
    if (h){
      const r = h.getBoundingClientRect(), k = kok.querySelector(".rh-kart").offsetHeight;
      scrollTo({top:scrollY+r.top-Math.max(20, (innerHeight-r.height-k-22)/2), behavior:"instant"});
    }
    yerlestir();
  }
  function yerlestir(){
    if (!kok || !hazir) return;
    const h = hedef(), isik = kok.querySelector(".rh-isik"), ok = kok.querySelector(".rh-ok"), k = kok.querySelector(".rh-kart");
    const W = document.documentElement.clientWidth, H = innerHeight, kw = k.offsetWidth, kh = k.offsetHeight;
    isik.hidden = ok.hidden = !h;
    kok.className = "rh"+(h || adim.hareket === "kapat" ? "" : adim.hareket ? " hafif" : " koyu");
    if (!h){ k.style.left = (W-kw)/2+"px"; k.style.top = (adim.hareket ? H-kh-Math.min(90, H*.1) : Math.max(12, (H-kh)/2))+"px"; return; }
    const r = h.getBoundingClientRect(), P = 6, orta = r.left+r.width/2;
    Object.assign(isik.style, {left:r.left-P+"px", top:r.top-P+"px", width:r.width+2*P+"px", height:r.height+2*P+"px"});
    const altta = r.bottom+22+kh <= H-8, ustte = !altta && r.top-22-kh >= 8;
    const top = altta ? r.bottom+22 : ustte ? r.top-22-kh : H-kh-8, left = Math.max(12, Math.min(W-kw-12, orta-kw/2));
    k.style.left = left+"px"; k.style.top = top+"px";
    ok.hidden = !altta && !ustte;   // kart hedefin üstüne binmek zorunda kaldıysa ok gösterilmez
    ok.style.left = Math.max(left+24, Math.min(left+kw-24, orta))+"px"; ok.style.top = (altta ? top-8 : top+kh-10)+"px";
  }
  // sayfa kendini yeniden çizebilir (dakika değişimi, veri gelmesi); öğrenci hareketi yapınca sonraki adıma geçilir
  function bak(){
    if (!kok || !hazir || gecis) return;
    if (adim.bitti && adim.bitti()){
      kok.querySelector(".rh-dene").textContent = "✓ Oldu"; kok.querySelector(".rh-parmak").hidden = true;
      gecis = setTimeout(() => { gecis = 0; goster(no+1, 1); }, 700); return;
    }
    if (!adim.davet && rota() !== adim.yer) return kapat();   // telefonun geri tuşu: rehber yolu kapatmaz
    yerlestir();
  }
  async function goster(n, yon){
    if (n < 0) return; if (n >= L.length) return kapat();
    clearTimeout(gecis); gecis = 0; const bu = ++tur;
    hazir = false; no = n; adim = L[n];
    if (!adim.davet){
      if (!adim.menu) menu(false);
      git(adim.yer); if (adim.menu) menu(true);
      if (adim.once) adim.once();
      // sayfa çizilene ve menü yerine oturana kadar kısa bekleme; hedef çıkmazsa adım atlanır
      for (let i = 0; i < 25; i++){ if (i && (!adim.hedef || hedef())) break; await new Promise(o => setTimeout(o, adim.hareket ? 280 : 80)); if (bu !== tur || !kok) return; }
      if (adim.hedef && !hedef()) return goster(n+yon, yon);
    }
    hazir = true; ciz();
  }
  function basla(){
    donus = kok ? donus : document.activeElement; if (!kok) kur();
    ss.set(BU, "1"); git("ana");
    L = ADIMLAR.filter(a => !a.varsa || a.varsa()); goster(0, 1);
  }

  /* ---------- kendiliğinden öneri ---------- */
  const uygun = () => !B.classList.contains("guest") && !B.classList.contains("onaysiz") && !B.classList.contains("tmh-big") && rota() === "ana" && !document.hidden &&
    !bul(".drawer.open,dialog[open],#scrim:not([hidden])") && !!bul(".hm-lunch-list,.hm-lunch-meta");
  let bekliyor = !window.HS_ORNEK && !ss.get(BU) && !ss.get("haber_tanitim_bu") && (+ls.get(SAYI) || 0) < EN_COK;
  if (bekliyor){
    const t = setInterval(() => {
      if (kok || ss.get(BU) || ss.get("haber_tanitim_bu")){ clearInterval(t); bekliyor = false; return; }
      if (!uygun()) return;
      clearInterval(t); bekliyor = false; ls.set(SAYI, String((+ls.get(SAYI) || 0)+1)); ss.set(BU, "1");
      donus = null; kur(); L = [DAVET]; goster(0, 1);
    }, 1000);
  }
  // Kılavuz sayfasındaki düğme
  document.addEventListener("click", e => { if (e.target.closest("[data-rehber-ac]") && !kok){ ls.set(SAYI, String(BITTI)); basla(); } });
  // tanıtım afişi (index.html sonu) rehberle aynı açılışta çıkmaz
  window.HmRehber = {mesgul:() => bekliyor || !!kok || !!ss.get(BU)};
})();
