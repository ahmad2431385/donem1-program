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
  let DATA=null, error="", selected=todayISO(), month=parseISO(selected);
  const byDate = () => new Map((DATA?.dates || []).map(x => [x.date,x]));
  const record = s => byDate().get(s) || null;
  const calorieText = () => DATA?.calorieNote || "Resmî kaynakta sayısal kcal değeri bulunmuyor.";

  function homeCard(date) {
    const lunch=record(date)?.meals?.lunch;
    const items=Array.isArray(lunch) ? lunch : (Array.isArray(lunch?.items) ? lunch.items : null);
    const list=items?.length
      ? '<ul class="hm-lunch-list">'+items.map(x=>'<li>'+esc(x)+'</li>').join("")+'</ul>'
      : '<p class="hm-lunch-meta">'+(error?"Yemek menüsü şu anda yüklenemiyor.":"Bu tarih için öğle menüsü erişilebilir kayıtlarda görünmüyor.")+'</p>';
    const kcal=lunch?.kcal ? (lunch.kcalType==="estimate" ? "Yaklaşık "+esc(lunch.kcal)+" kcal" : esc(lunch.kcal)+" kcal") : "Resmî listede sayısal kcal değeri yok";
    return '<section class="hm-card hm-lunch" aria-label="Bugünün öğle yemeği">'+
      '<div class="hm-lunch-head"><span class="hm-lunch-title">🍽️ Bugünün öğle yemeği</span><span class="hm-lab">Çapa</span></div>'+
      list+'<div class="hm-lunch-meta">Kalori: '+kcal+'</div>'+
      '<button type="button" class="ym-meal-link" data-yemek-go>Yemek takvimini aç <span aria-hidden="true">›</span></button></section>';
  }

  function mealHTML(key,title,meal) {
    const items=Array.isArray(meal) ? meal : (Array.isArray(meal?.items) ? meal.items : null);
    const body=items?.length
      ? '<ul class="ym-items">'+items.map(x=>'<li>'+esc(x)+'</li>').join("")+'</ul>'
      : '<p class="ym-missing">Bu öğün için erişebildiğimiz resmî menü kaydında bilgi bulunmuyor.</p>';
    const kcal=meal?.kcal ? (meal.kcalType==="estimate" ? "Yaklaşık "+esc(meal.kcal)+" kcal (tahmini)" : esc(meal.kcal)+" kcal") : "Sayısal kcal değeri resmî kaynakta yayımlanmamış.";
    return '<section class="ym-meal" aria-labelledby="ym-'+key+'"><div class="ym-mealhead"><h4 id="ym-'+key+'">'+title+'</h4></div>'+
      body+'<div class="ym-kcal"><span>Kalori</span><b>'+kcal+'</b></div></section>';
  }

  function calendarHTML() {
    const y=month.getFullYear(), m=month.getMonth(), first=new Date(y,m,1,12);
    const count=new Date(y,m+1,0,12).getDate(), offset=(first.getDay()+6)%7;
    const total=Math.ceil((offset+count)/7)*7, today=todayISO();
    let cells="";
    for(let i=0;i<total;i++){
      const day=i-offset+1;
      if(day<1||day>count){cells+='<span class="ym-empty" aria-hidden="true"></span>';continue;}
      const d=y+"-"+String(m+1).padStart(2,"0")+"-"+String(day).padStart(2,"0");
      const entry=record(d);
      const hasData=!!entry&&MEALS.some(([key])=>{const meal=entry.meals?.[key];return Array.isArray(meal)?meal.length:!!meal?.items?.length;});
      cells+='<button type="button" class="ym-day'+(hasData?" has-data":"")+'" data-ym-day="'+d+'" aria-pressed="'+(d===selected?"true":"false")+'"'+(d===today?' aria-current="date"':"")+' aria-label="'+esc(fmtDate(d))+(hasData?", menü verisi var":"")+'">'+day+'</button>';
    }
    return '<section class="card ym-calendar" aria-label="Yemek takvimi"><div class="ym-monthbar">'+
      '<button type="button" class="ym-monthbtn" data-ym-month="-1" aria-label="Önceki ay">‹</button>'+
      '<h3>'+esc(fmtMonth(month))+'</h3>'+
      '<button type="button" class="ym-monthbtn" data-ym-month="1" aria-label="Sonraki ay">›</button></div>'+
      '<div class="ym-weekdays" aria-hidden="true">'+WEEK.map(x=>'<span>'+x+'</span>').join("")+'</div>'+
      '<div class="ym-grid">'+cells+'</div><div class="ym-legend"><span><i class="ym-dot"></i>Menü verisi bulunan gün</span><span><i class="ym-dot today"></i>Bugün</span></div></section>';
  }

  function render() {
    if(document.body.dataset.route!=="yemek") return;
    const entry=record(selected);
    const meals=MEALS.map(([key,title])=>mealHTML(key,title,entry?.meals?.[key])).join("");
    const status=error
      ? '<p class="ym-status">Menü dosyası yüklenemedi. Sayfayı yenileyip yeniden deneyin.</p>'
      : '<p class="ym-status">Nokta bulunan günlerde erişilebilir menü verisi vardır. Diğer öğünler için erişilebilir yayımlanmış kayıt bulunamadı.</p>';
    const sources=(DATA?.source||[]).map(s=>'<a href="'+esc(s.url)+'" target="_blank" rel="noopener">'+esc(s.name)+' ↗</a>').join("");
    view.innerHTML='<header class="ym-intro"><h2>Yemek Takvimi</h2><p>Çapa Kampüsü · Kahvaltı, öğle ve akşam yemeği</p></header>'+
      calendarHTML()+'<div class="ym-selected"><div><h3>'+esc(fmtDate(selected))+'</h3><p>Seçili günün üç öğünü</p></div></div>'+
      '<div class="ym-meals">'+meals+'</div><div class="ym-note"><b>Kalori bilgisi hakkında:</b> '+esc(calorieText())+'</div>'+
      status+'<section class="ym-sources" aria-label="Kaynaklar">'+sources+'</section>';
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
    const dayBtn=event.target.closest("[data-ym-day]");
    if(dayBtn){selected=dayBtn.dataset.ymDay;month=parseISO(selected);render();}
  });

  document.addEventListener("click",event=>{
    if(!event.target.closest("[data-yemek-go]")) return;
    if(location.hash!=="#yemek") location.hash="#yemek";
  });
  window.addEventListener("hm-route",render);
  window.YemekUI={homeCard,render};

  fetch("./yemek.json",{cache:"no-store"})
    .then(response=>{if(!response.ok)throw new Error("Yemek verisi alınamadı: "+response.status);return response.json();})
    .then(json=>{
      if(!json||json.schemaVersion!==1||!Array.isArray(json.dates))throw new Error("Yemek verisi biçimi geçersiz");
      DATA=json;
      if(!record(selected)&&DATA.dates.length){
        const first=DATA.dates.find(x=>x.date.slice(0,7)===selected.slice(0,7));
        if(!first&&selected.slice(0,7)<DATA.dates[0].date.slice(0,7)){selected=DATA.dates[0].date;month=parseISO(selected);}
      }
      window.dispatchEvent(new Event("hm-route"));
    })
    .catch(err=>{error=String(err?.message||err);window.dispatchEvent(new Event("hm-route"));});
})();