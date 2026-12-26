/* Hemsefer · Çapa Yemek Takvimi
   Ayrı modül: mevcut program/harita/not hesaplama mantığına müdahale etmez. */
(() => {
  "use strict";
  const $ = id => document.getElementById(id);
  const view = $("yemekView");
  if (!view) return;
  const MEALS = [["breakfast","Kahvaltı"],["lunch","Öğle yemeği"],["dinner","Akşam yemeği"]];
  const WEEK = ["Pt","Sa","Ça","Pe","Cu","Ct","Pz"];
  const esc = value => String(value ?? "").replace(/[&<>"']/g, ch => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[ch]));
  const todayISO = () => new Intl.DateTimeFormat("sv-SE",{timeZone:"Europe/Istanbul",year:"numeric",month:"2-digit",day:"2-digit"}).format(new Date());
  const parseISO = s => { const a=String(s).split("-").map(Number); return new Date(a[0],a[1]-1,a[2],12); };
  const iso = d => d.getFullYear()+"-"+String(d.getMonth()+1).padStart(2,"0")+"-"+String(d.getDate()).padStart(2,"0");
  const fmtDate = s => new Intl.DateTimeFormat("tr-TR",{timeZone:"Europe/Istanbul",weekday:"long",day:"numeric",month:"long",year:"numeric"}).format(parseISO(s));
  const fmtMonth = d => new Intl.DateTimeFormat("tr-TR",{timeZone:"Europe/Istanbul",month:"long",year:"numeric"}).format(d);
  let DATA=null, error="", selected=todayISO(), month=parseISO(selected), ayAcik=false;
  // Ay / hafta görünümü bu cihazda hatırlanır; yalnız "Bütün ay" / "Haftayı göster" düğmesi değiştirir.
  const GORUNUM_KEY="yemek_gorunum";
  try { ayAcik=localStorage.getItem(GORUNUM_KEY)==="ay"; } catch(e) {}
  const byDate = () => new Map((DATA?.dates || []).map(x => [x.date,x]));
  const record = s => byDate().get(s) || null;

  const lunchItems = date => { const l=record(date)?.meals?.lunch; return Array.isArray(l) ? l : (Array.isArray(l?.items) ? l.items : null); };
  // Vegan menü SKS'de günde tek listedir (öğle). Seçim bu cihazda saklanır; ana ekran kartı ve Yemek Takvimi ortak kullanır.
  const VEGAN_KEY="yemek_vegan";
  let veganSecili=false;
  try { veganSecili=localStorage.getItem(VEGAN_KEY)==="1"; } catch(e) {}
  const veganItems = date => { const v=record(date)?.meals?.vegan; return Array.isArray(v?.items)&&v.items.length ? v.items : null; };
  const veganVar = () => (DATA?.dates||[]).some(x=>x.meals?.vegan?.items?.length);
  const veganAcik = () => veganSecili&&veganVar();   // kaynakta hiç vegan menü yoksa düğme çıkmaz, normal menü görünür
  const veganBtn = () => veganVar()
    ? '<button type="button" class="ym-vegan-btn" data-yemek-vegan>'+(veganSecili?"🍽️ Normal menü":"🌱 Vegan menü")+'</button>' : "";
  // Yemek Takvimi'nde iki seçenek yan yana durur
  const veganSec = () => veganVar()
    ? '<div class="ym-sec" role="group" aria-label="Menü türü">'+[["0","Normal"],["1","🌱 Vegan"]].map(([v,t])=>'<button type="button" data-yemek-vegan="'+v+'" aria-pressed="'+((v==="1")===veganSecili)+'">'+t+'</button>').join("")+'</div>' : "";
  const VEGAN_NOT="SKS'nin vegan listesi. Çapa'da verildiğini yemekhaneye sorun.";
  const addDays = (s,n) => { const d=parseISO(s); d.setDate(d.getDate()+n); return iso(d); };
  // Akşam (18.00'den sonra) kart bir sonraki öğle yemeğini gösterir: menüsü olan ilk gün (hafta sonu ve tatil atlanır).
  function nextLunch(today) {
    const day=(DATA?.dates||[]).map(x=>x.date).filter(d=>d>today&&lunchItems(d)?.length).sort()[0]||addDays(today,1);
    const title=day===addDays(today,1) ? "Yarının"
      : new Intl.DateTimeFormat("tr-TR",day<=addDays(today,6)?{weekday:"long"}:{day:"numeric",month:"long",weekday:"long"}).format(parseISO(day));
    return [day,title];
  }

  function homeCard(today, evening) {
    // hafta sonu kart bugünü değil, sıradaki öğle yemeğini (çoğunlukla pazartesi) gösterir
    const haftaSonu=[0,6].includes(parseISO(today).getDay());
    const [date,when]=evening||haftaSonu ? nextLunch(today) : [today,"Bugünün"];
    const vegan=veganAcik(), items=vegan ? veganItems(date) : lunchItems(date);
    const title=when+(vegan ? " vegan menüsü" : " öğle yemeği");
    const list=items?.length
      ? '<ul class="hm-lunch-list">'+items.map(x=>'<li>'+esc(x)+'</li>').join("")+'</ul>'
      : '<p class="hm-lunch-meta">'+(error?"Yemek menüsü şu anda yüklenemiyor.":vegan?"Bu tarih için vegan menü yayımlanmamış.":"Bu tarih için öğle menüsü erişilebilir kayıtlarda görünmüyor.")+'</p>';
    return '<section class="hm-card hm-lunch" aria-label="'+title+'">'+
      '<div class="hm-lunch-head"><span class="hm-lunch-title">'+(vegan?"🌱 ":"🍽️ ")+title+'</span><span class="hm-lab">Çapa</span></div>'+
      list+(vegan&&items?'<p class="hm-lunch-meta">'+VEGAN_NOT+'</p>':"")+veganBtn()+
      '<button type="button" class="ym-meal-link" data-yemek-go>Yemek takvimini aç <span aria-hidden="true">›</span></button></section>';
  }

  function mealHTML(key,title,meal) {
    const items=Array.isArray(meal) ? meal : (Array.isArray(meal?.items) ? meal.items : null);
    const body=items?.length
      ? '<ul class="ym-items">'+items.map(x=>'<li>'+esc(x)+'</li>').join("")+'</ul>'
      : '<p class="ym-missing">Bu öğün için erişebildiğimiz resmî menü kaydında bilgi bulunmuyor.</p>';
    return '<section class="ym-meal" aria-labelledby="ym-'+key+'"><div class="ym-mealhead"><h4 id="ym-'+key+'">'+title+'</h4></div>'+
      body+'</section>';
  }

  const menuVar = d => { const e=record(d); return veganAcik() ? !!veganItems(d) : !!e&&MEALS.some(([key])=>{const meal=e.meals?.[key];return Array.isArray(meal)?meal.length:!!meal?.items?.length;}); };
  function dayBtn(d, cls, inner) {
    const has=menuVar(d);
    return '<button type="button" class="'+cls+(has?" has-data":"")+'" data-ym-day="'+d+'" aria-pressed="'+(d===selected?"true":"false")+'"'+(d===todayISO()?' aria-current="date"':"")+' aria-label="'+esc(fmtDate(d))+(has?", menü verisi var":"")+'">'+inner+'</button>';
  }

  // Varsayılan görünüm seçili günün haftasıdır; "Bütün ay" aylık takvimi açar.
  function calendarHTML() {
    const toggle='<button type="button" class="ym-aybtn" data-ym-ay aria-expanded="'+ayAcik+'">'+(ayAcik?"Haftayı göster ▴":"Bütün ay ▾")+'</button>';
    if(!ayAcik){
      const mon=addDays(selected,-((parseISO(selected).getDay()+6)%7));
      return '<section class="card ym-calendar" aria-label="Yemek takvimi, seçili hafta"><div class="ym-haftabar"><div class="ym-haftanav">'+
        '<button type="button" class="ym-monthbtn" data-ym-week="-7" aria-label="Önceki hafta">‹</button>'+
        '<h3>'+esc(fmtMonth(parseISO(selected)))+'</h3>'+
        '<button type="button" class="ym-monthbtn" data-ym-week="7" aria-label="Sonraki hafta">›</button></div>'+toggle+'</div>'+
        '<div class="ym-hafta">'+WEEK.map((g,i)=>{const d=addDays(mon,i);return dayBtn(d,"ym-hgun",'<small>'+g+'</small>'+parseISO(d).getDate());}).join("")+'</div>'+
        '<div class="ym-legend"><span><i class="ym-dot"></i>Menü verisi bulunan gün</span><span><i class="ym-dot today"></i>Bugün</span>'+
        '<button type="button" class="ym-bugun" data-ym-bugun'+(selected===todayISO()?" disabled":"")+'>Bugün</button></div></section>';
    }
    const y=month.getFullYear(), m=month.getMonth(), first=new Date(y,m,1,12);
    const count=new Date(y,m+1,0,12).getDate(), offset=(first.getDay()+6)%7;
    const total=Math.ceil((offset+count)/7)*7;
    let cells="";
    for(let i=0;i<total;i++){
      const day=i-offset+1;
      cells+=day<1||day>count ? '<span class="ym-empty" aria-hidden="true"></span>'
        : dayBtn(y+"-"+String(m+1).padStart(2,"0")+"-"+String(day).padStart(2,"0"),"ym-day",day);
    }
    return '<section class="card ym-calendar" aria-label="Yemek takvimi"><div class="ym-monthbar">'+
      '<button type="button" class="ym-monthbtn" data-ym-month="-1" aria-label="Önceki ay">‹</button>'+
      '<h3>'+esc(fmtMonth(month))+'</h3>'+
      '<button type="button" class="ym-monthbtn" data-ym-month="1" aria-label="Sonraki ay">›</button></div>'+
      '<div class="ym-weekdays" aria-hidden="true">'+WEEK.map(x=>'<span>'+x+'</span>').join("")+'</div>'+
      '<div class="ym-grid">'+cells+'</div><div class="ym-legend"><span><i class="ym-dot"></i>Menü verisi bulunan gün</span><span><i class="ym-dot today"></i>Bugün</span>'+toggle+'</div></section>';
  }

  function render() {
    if(document.body.dataset.route!=="yemek") return;
    const entry=record(selected);
    const vegan=veganAcik();
    const meals=vegan ? mealHTML("vegan","🌱 Vegan menü",entry?.meals?.vegan)+'<p class="ym-status">'+VEGAN_NOT+'</p>'
      : MEALS.map(([key,title])=>mealHTML(key,title,entry?.meals?.[key])).join("");
    const monthlySource=(DATA?.source||[]).find(s=>/Aylık yemek menüsü/i.test(s.name)) || (DATA?.source||[])[0];
    const sourceLink=monthlySource
      ? '<section class="ym-sources" aria-label="Kaynak"><a href="'+esc(monthlySource.url)+'" target="_blank" rel="noopener">'+esc(monthlySource.name)+' ↗</a></section>'
      : "";
    view.innerHTML=calendarHTML()+'<div class="ym-selected"><h2>'+esc(new Intl.DateTimeFormat("tr-TR",{weekday:"long",day:"numeric",month:"long"}).format(parseISO(selected)))+'</h2>'+veganSec()+'</div>'+
      '<div class="ym-meals">'+meals+'</div>'+sourceLink;
  }

  view.addEventListener("click",event=>{
    const monthBtn=event.target.closest("[data-ym-month]");
    if(monthBtn){
      const next=new Date(month.getFullYear(),month.getMonth()+Number(monthBtn.dataset.ymMonth),1,12);
      month=next;
      const maxDay=new Date(next.getFullYear(),next.getMonth()+1,0,12).getDate();
      const oldDay=parseISO(selected).getDate();
      selected=iso(new Date(next.getFullYear(),next.getMonth(),Math.min(oldDay,maxDay),12));
      render(); return;
    }
    const weekBtn=event.target.closest("[data-ym-week]");
    if(weekBtn){
      const step=weekBtn.dataset.ymWeek;
      selected=addDays(selected,Number(step));month=parseISO(selected);render();
      view.querySelector('[data-ym-week="'+step+'"]')?.focus({preventScroll:true});return;
    }
    if(event.target.closest("[data-ym-bugun]")){
      selected=todayISO();month=parseISO(selected);render();
      view.querySelector('[data-ym-day="'+selected+'"]')?.focus({preventScroll:true});return;
    }
    const dayBtn=event.target.closest("[data-ym-day]");
    if(dayBtn){selected=dayBtn.dataset.ymDay;month=parseISO(selected);render();view.querySelector('[data-ym-day="'+selected+'"]')?.focus({preventScroll:true});return;}
    if(event.target.closest("[data-ym-ay]")){ayAcik=!ayAcik;try { localStorage.setItem(GORUNUM_KEY,ayAcik?"ay":"hafta"); } catch(e) {}month=parseISO(selected);render();view.querySelector("[data-ym-ay]")?.focus({preventScroll:true});}
  });

  document.addEventListener("click",event=>{
    const vb=event.target.closest("[data-yemek-vegan]");
    if(vb){
      const kap=vb.closest("#yemekView") ? "#yemekView" : ".hm-lunch";
      veganSecili=vb.dataset.yemekVegan ? vb.dataset.yemekVegan==="1" : !veganSecili;
      try { localStorage.setItem(VEGAN_KEY,veganSecili?"1":"0"); } catch(e) {}
      window.dispatchEvent(new Event("hm-yemek-data"));   // ana ekran kartı
      render();
      document.querySelector(kap+' [data-yemek-vegan="'+vb.dataset.yemekVegan+'"]')?.focus({preventScroll:true});
      return;
    }
    if(!event.target.closest("[data-yemek-go]")) return;
    if(location.hash!=="#yemek") location.hash="#yemek";
  });
  window.addEventListener("hm-route",render);
  window.YemekUI={homeCard,render};

  let loadingData=null, lastDataFetch=0;
  async function loadMenuData(force=false) {
    if(loadingData) return loadingData;
    if(!force && Date.now()-lastDataFetch<60000) return;
    lastDataFetch=Date.now();
    loadingData=(async()=>{
      const dataURL=new URL("./yemek.json",location.href);
      dataURL.searchParams.set("v","20261209-menu-refresh-1");
      dataURL.searchParams.set("t",String(Date.now()));
      const response=await fetch(dataURL.toString(),{
        cache:"no-store",
        headers:{"Accept":"application/json"}
      });
      if(!response.ok) throw new Error("Yemek verisi alınamadı: "+response.status);
      const json=await response.json();
      if(!json||json.schemaVersion!==1||!Array.isArray(json.dates)||!json.dates.length)
        throw new Error("Yemek verisi biçimi geçersiz veya boş");
      DATA=json;
      error="";
      if(!record(selected)&&DATA.dates.length){
        const todayRecord=DATA.dates.find(x=>x.date===todayISO());
        const first=DATA.dates.find(x=>x.date.slice(0,7)===selected.slice(0,7));
        if(todayRecord){selected=todayRecord.date;month=parseISO(selected);}
        else if(!first&&selected.slice(0,7)<DATA.dates[0].date.slice(0,7)){
          selected=DATA.dates[0].date;month=parseISO(selected);
        }
      }
      // Ana ekran ve yemek takvimi aynı yeni veriyle yeniden çizilsin.
      window.dispatchEvent(new Event("hm-yemek-data"));
      window.dispatchEvent(new Event("hm-route"));
    })().catch(err=>{
      error=String(err?.message||err);
      window.dispatchEvent(new Event("hm-yemek-data"));
      window.dispatchEvent(new Event("hm-route"));
    }).finally(()=>{loadingData=null;});
    return loadingData;
  }

  // Ana ekrana eklenmiş uygulama uyku modundan dönünce güncel menüyü yeniden al.
  window.addEventListener("pageshow",()=>loadMenuData());
  window.addEventListener("focus",()=>loadMenuData());
  document.addEventListener("visibilitychange",()=>{if(!document.hidden)loadMenuData();});
  loadMenuData(true);
})();