/* Örnek program: tanıtım sayfasındaki "Hemsefer'i keşfet" sitenin kendisini /?ornek adresiyle bir çerçevede açar (index.html başı).
   Saat 17 Aralık 2026 Perşembe sabahından ilerler; kayıtlar bellekte durur (gerçek öğrencinin cihazındaki kayıtlara dokunulmaz);
   program, sözlük ve menü bu klasördeki sabit dosyalardan gelir (Türkçe Tıp Dönem 2, G1 grubu; öğretim üyesi adları çıkarılmıştır).
   Örnek menüdeki vegan listeler SKS'nin 28-31 Aralık 2026 listeleridir, 14 Aralık'tan başlayarak günlere dağıtılmıştır. */
(()=>{const R=Date,o=R.parse("2026-12-17T08:05:00+03:00")-R.now();window.Date=class Date extends R{constructor(...a){a.length?super(...a):super(R.now()+o)}static now(){return R.now()+o}}})();
(()=>{const m=new Map(Object.entries({ogrNo:"0101260000",ogrDonem:"2",yasalOkundu2:"1","onay2_0101260000":"2026-12-01T00:00:00Z",odak_ayar:'{"view":"lcd","dskin":0,"bg":"k80","fv":4}'}));
Object.defineProperty(window,"localStorage",{configurable:true,value:{getItem:k=>m.has(k)?m.get(k):null,setItem:(k,v)=>{m.set(String(k),String(v))},removeItem:k=>{m.delete(k)},clear:()=>m.clear(),key:i=>[...m.keys()][i]??null,get length(){return m.size}}});})();
(()=>{const F=window.fetch.bind(window),J=x=>Promise.resolve(new Response(JSON.stringify(x),{headers:{"content-type":"application/json"}}));
window.fetch=(u,o)=>{const s=String(u&&u.url||u),p=new URL(s,location.href);
if(p.origin===location.origin){const d=p.pathname.slice(1);
if(d==="api/ogrenci")return J({"2":["G","g1","pdo:g1","an:3"]});if(d.startsWith("api/donem/"))return F("/ornek/d2.json",o);
if(/^(durum|desc|yemek|ezan)\.json$/.test(d))return F("/ornek/"+d,o);if(d.startsWith("api/"))return Promise.resolve(new Response("{}",{status:403}));return F(u,o);}
if(p.hostname!=="api.open-meteo.com")return F(u,o);
/* hava: örnek gün için üretilmiş değerler */
const q=new URL(s).searchParams,N=+(q.get("forecast_days")||7),G=new Date(Date.now()+108e5).toISOString().slice(0,10),gun=i=>new Date(Date.parse(G)+i*864e5).toISOString().slice(0,10),h0=+new Date(Date.now()+108e5).toISOString().slice(11,13);
const isi=(g,h)=>9+Math.sin(g*1.3)*2.5+Math.sin((h-9)/24*2*Math.PI)*3,kod=g=>[3,2,61,3,1,2,80][g%7];
const D=(k,g,h)=>{const t=isi(g,h);if(/weather_code/.test(k))return kod(g);if(k==="is_day")return h>=8&&h<18?1:0;if(/apparent/.test(k))return +(t-2).toFixed(1);if(/temperature/.test(k))return +t.toFixed(1);if(/humidity/.test(k))return 72;if(/probability/.test(k))return kod(g)>50?65:10;if(/precip|rain/.test(k))return kod(g)>50?1.2:0;if(/direction/.test(k))return 20;if(/gust/.test(k))return 28;if(/wind/.test(k))return 14;if(/uv/.test(k))return h>9&&h<16?1.5:0;if(/pressure/.test(k))return 1016;if(/visib/.test(k))return 18000;if(/cloud/.test(k))return 60;return 0};
const L=k=>(q.get(k)||"").split(",").filter(Boolean),c={time:G+"T"+String(h0).padStart(2,"0")+":00"},hr={time:[]},dy={time:[]};L("current").forEach(k=>c[k]=D(k,0,h0));L("hourly").forEach(k=>hr[k]=[]);L("daily").forEach(k=>dy[k]=[]);
for(let g=0;g<N;g++){dy.time.push(gun(g));L("daily").forEach(k=>dy[k].push(k==="sunrise"?gun(g)+"T08:25":k==="sunset"?gun(g)+"T17:39":D(k,g,/_min/.test(k)?3:15)));for(let h=0;h<24;h++){hr.time.push(gun(g)+"T"+String(h).padStart(2,"0")+":00");L("hourly").forEach(k=>hr[k].push(D(k,g,h)))}}
return J({current:c,hourly:hr,daily:dy});};})();
document.head.insertAdjacentHTML("beforeend",'<style>#logout,#staleBox{display:none!important}</style>');
/* Geri bildirim: örnek kapanır, tanıtım sayfasındaki gerçek form açılır (örnekten sunucuya istek gitmez) */
addEventListener("click",e=>{if(!e.target.closest||!e.target.closest('[data-go="bildir"],[href="#bildir"]'))return;e.preventDefault();e.stopImmediatePropagation();
parent.document.getElementById("ornek").close();parent.location.hash="bildir";},true);
