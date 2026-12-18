// Hemsefer animasyonları: React Bits bileşenleri sayfaya küçük adacıklar hâlinde takılır (çıktı: ../canli.js).
// Sayfanın kodu bu dosyayı bilmez: dosya yüklenmezse ya da hata verirse Hemsefer animasyonsuz, aynen çalışır.
// Animasyon bitince adacık sökülür ve yerine düz metin kalır. "Hareketi azalt" açıksa hiçbir şey yapılmaz.
import { render } from 'preact';
import BlurText from './react-bits/BlurText.jsx';
import CountUp from './react-bits/CountUp.jsx';
import ClickSpark from './react-bits/ClickSpark.jsx';
import SoftAurora from './react-bits/SoftAurora.jsx';
import auroraCss from './react-bits/SoftAurora.css';

const $ = id => document.getElementById(id);
const gorunur = e => e.getClientRects().length > 0;
const misafir = () => document.body.classList.contains('guest');

// node yerine bileşeni koyar; animasyon bitince (ya da en geç 4 sn sonra) özgün düğümü geri getirir
function tak(node, bilesen) {
  const yer = document.createElement('span');
  yer.dataset.canli = '';
  node.replaceWith(yer);
  let bitti = false;
  const bitir = () => {
    if (bitti) return;
    bitti = true;
    render(null, yer);
    yer.replaceWith(node);   // sayfa bu arada yeniden çizdiyse yer belgede değildir, etkisi olmaz
  };
  render(bilesen(() => setTimeout(bitir)), yer);
  setTimeout(bitir, 4000);
}

// Bir alan her yeniden çizildiğinde bakar; aynı değer aynı açılışta ikinci kez canlandırılmaz
function izle(alan, bul, bilesen) {
  if (!alan) return;
  let son = null;
  const bak = () => {
    if (alan.querySelector('[data-canli]')) return;
    const n = bul(), t = n && n.data.trim();
    if (!t || t === son || !gorunur(alan)) return;
    son = t;
    tak(n, bit => bilesen(t, bit));
  };
  new MutationObserver(bak).observe(alan, { childList: true, subtree: true });
  new MutationObserver(bak).observe(document.body, { attributes: true, attributeFilter: ['class', 'data-route'] });   // onay verilince ya da sayfaya dönülünce
  bak();
}

function selamlama() {
  const h = $('hmHello');
  // "Merhaba" sayfanın yer tutucusu: asıl selamlama yazılınca canlanır
  izle(h, () => (h.firstChild && h.firstChild.nodeType === 3 && h.firstChild.data !== 'Merhaba' ? h.firstChild : null),
    (t, bit) => <BlurText text={t} animateBy="letters" delay={28} stepDuration={0.22} trigger="load" onAnimationComplete={bit} />);
}

function sayac() {
  const g = $('hmBody');
  izle(g, () => {
    const n = g.querySelector('.hm-exam .hm-big')?.firstChild;
    return n && n.nodeType === 3 && /^\d+$/.test(n.data.trim()) && +n.data > 1 ? n : null;
  }, (t, bit) => <CountUp to={+t} duration={0.9} trigger="load" onEnd={bit} />);
}

// Giriş ekranının arkasında yavaş ışık; giriş yapılınca ya da başka sayfaya geçilince kaldırılır
function arkaPlan() {
  if (navigator.connection?.saveData) return;
  let yer = null, tema = null;
  const koyuMu = () => (document.documentElement.dataset.theme || (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light')) === 'dark';
  const bak = () => {
    const ac = misafir() && document.body.dataset.route === 'program' && !$('loginView').hidden;
    if (!ac) {
      if (yer) { render(null, yer); yer.remove(); yer = null; tema = null; }
      return;
    }
    if (!yer) { yer = document.createElement('div'); yer.className = 'canli-arka'; yer.setAttribute('aria-hidden', 'true'); document.body.prepend(yer); }
    const koyu = koyuMu();
    if (tema === koyu) return;
    tema = koyu;
    yer.classList.toggle('koyu', koyu);
    render(<SoftAurora speed={0.35} brightness={koyu ? 0.8 : 1} color1={koyu ? '#4cc9a4' : '#0b6b55'} color2={koyu ? '#2457a6' : '#4cc9a4'} spectrum={0.15}
      lightMode={!koyu} enableMouseInteraction={false} clickPulse={false} />, yer);
  };
  const g = new MutationObserver(bak);
  g.observe(document.body, { attributes: true, attributeFilter: ['class', 'data-route'] });
  g.observe($('loginView'), { attributes: true, attributeFilter: ['hidden'] });
  g.observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });
  matchMedia('(prefers-color-scheme: dark)').addEventListener('change', bak);
  bak();
}

const EGRI = 'cubic-bezier(.22,1,.36,1)';

// Sayfa açılınca kartlar sırayla gelir. Dakikalık yeniden çizimler tekrar oynatmaz (yalnız sayfa değişince çağrılır).
function kademe() {
  const KAP = { ana: '#hmBody', notlar: '#notView', hava: '#hvMain', yemek: '#yemekView' };
  let son = null;
  addEventListener('hm-route', () => {
    const r = document.body.dataset.route;
    if (r === son || misafir()) return;
    son = r;
    const k = KAP[r] && document.querySelector(KAP[r]);
    if (k) [...k.children].filter(gorunur).slice(0, 8).forEach((e, i) =>
      e.animate([{ opacity: 0, transform: 'translateY(14px)' }, { opacity: 1, transform: 'none' }], { duration: 340, delay: i * 45, easing: EGRI, fill: 'backwards' }));
  });
}

// Alt çubukta dokunulan simge ve değişen not ortalaması kısaca büyür
function vurgu() {
  const buyut = (e, k) => e && e.animate([{ transform: 'none' }, { transform: `scale(${k})`, offset: 0.4 }, { transform: 'none' }], { duration: 320, easing: 'ease-out' });
  $('tabbar').addEventListener('click', e => buyut(e.target.closest('button')?.querySelector('svg'), 1.22));
  const t = $('ntSum'), oku = () => t.querySelector('.ag b')?.textContent;
  let eski = oku();
  new MutationObserver(() => {
    const y = oku();
    if (y !== eski && eski && y !== '—' && gorunur(t)) buyut(t.querySelector('.ag b'), 1.14);
    eski = y;
  }).observe(t, { childList: true });
}

// Kutlama: koşullar onaylanınca ve bildirim gönderilince
function kivilcim() {
  let vur = null;
  const yer = document.createElement('div');   // baştan takılır: bileşen ilk basışta hazır olsun
  yer.className = 'canli-kivilcim';
  yer.setAttribute('aria-hidden', 'true');
  document.body.append(yer);
  render(<ClickSpark ref={x => { vur = x; }} sparkColor={['#0b6b55', '#4cc9a4', '#f0b45a']} sparkCount={14} sparkSize={12} sparkRadius={60} duration={650} />, yer);
  const at = e => { const r = e.getBoundingClientRect(); vur?.spark(r.left + r.width / 2, r.top + r.height / 2); };
  $('onayBtn')?.addEventListener('click', e => at(e.currentTarget), true);   // capture: düğme gizlenmeden önceki yeri
  const ok = $('bfOk');
  if (ok) new MutationObserver(() => { if (!ok.hidden) at(ok.querySelector('.ic') || ok); }).observe(ok, { attributes: true, attributeFilter: ['hidden'] });
}

if (!matchMedia('(prefers-reduced-motion: reduce)').matches) {
  const s = document.createElement('style');
  s.textContent = auroraCss + `
.canli-arka{position:absolute;inset:-190px 0 auto;height:560px;z-index:-1;pointer-events:none;opacity:.55;
  -webkit-mask-image:linear-gradient(#000 50%,transparent 95%);mask-image:linear-gradient(#000 50%,transparent 95%)}
.canli-kivilcim{position:fixed;inset:0;z-index:70;pointer-events:none}
.canli-arka.koyu{mix-blend-mode:screen}`;
  document.head.append(s);
  for (const f of [selamlama, sayac, arkaPlan, kademe, vurgu, kivilcim]) try { f(); } catch (e) { console.warn('animasyon', e); }
}
