// Güvenlik: bu vekil yalnız yemek menüsü güncelleyicisi (tools/yemek_guncelle.py) için vardır. SKS sayfası hemsefer.com
// adresinden sunulduğu için yanıtlara "sandbox" güvenlik ilkesi eklenir: tarayıcıda açılırsa sayfa ayrı (kökensiz) bir
// ortamda çalışır, betikleri hemsefer.com'da saklanan bilgilere (öğrenci numarası, notlar) erişemez. Güncelleyici bu ilkeyi
// atlayarak çalışır (bypass_csp). Yalnız okuma (GET/HEAD) geçirilir: form gönderimi vekilden geçmez.
export async function onRequest({ request }) {
  if (request.method !== "GET" && request.method !== "HEAD") {
    return new Response("Yalnız okuma istekleri", { status: 405, headers: { "Allow": "GET, HEAD, OPTIONS" } });
  }
  const incoming = new URL(request.url);
  const path = incoming.searchParams.get("path") || "/tr/yemek-listesi";

  // Bu uç nokta yalnızca İstanbul Üniversitesi SKS alan adına vekillik eder.
  // Başka hostlara istek gönderilmesine izin verilmez.
  if (!path.startsWith("/") || path.startsWith("//") || path.includes("\\") || path.includes("@")) {
    return new Response("Geçersiz kaynak yolu", { status: 400 });
  }

  const target = new URL(path, "https://sks.istanbul.edu.tr");
  if (target.hostname !== "sks.istanbul.edu.tr" || target.protocol !== "https:") {
    return new Response("İzin verilmeyen kaynak", { status: 400 });
  }

  const headers = new Headers();
  for (const name of ["accept", "accept-language", "content-type"]) {
    const value = request.headers.get(name);
    if (value) headers.set(name, value);
  }
  headers.set("User-Agent", "Mozilla/5.0 (compatible; HemseferMenuProxy/1.0; +https://hemsefer.com)");
  headers.set("Referer", "https://sks.istanbul.edu.tr/tr/yemek-listesi");
  headers.set("Origin", "https://sks.istanbul.edu.tr");

  const init = { method: request.method, headers, redirect: "follow" };

  const upstream = await fetch(target.toString(), init);
  let body = await upstream.text();
  const contentType = upstream.headers.get("content-type") || "text/plain; charset=utf-8";

  // Ana belge için göreli CSS/JS/XHR adreslerini SKS hostuna sabitle;
  // Playwright bu istekleri aynı güvenli vekil üzerinden geçirir.
  if (contentType.includes("text/html") && target.pathname.endsWith("/yemek-listesi")) {
    body = body.replace(/<head([^>]*)>/i, '<head$1><base href="https://sks.istanbul.edu.tr/">');
  }

  const responseHeaders = new Headers({
    "Content-Type": contentType,
    "Cache-Control": "no-store, max-age=0",
    "Content-Security-Policy": "sandbox allow-scripts allow-forms allow-popups",
    "X-Content-Type-Options": "nosniff",
    "X-Robots-Tag": "noindex, nofollow",
    "Referrer-Policy": "no-referrer",
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Methods": "GET, HEAD, OPTIONS",
    "Access-Control-Allow-Headers": "Content-Type, Accept, X-Requested-With",
    "X-Hemsefer-Upstream-Status": String(upstream.status),
    "X-Hemsefer-Upstream-URL": upstream.url
  });
  return new Response(body, { status: upstream.status, headers: responseHeaders });
}

export async function onRequestOptions() {
  return new Response(null, {
    status: 204,
    headers: {
      "Access-Control-Allow-Origin": "*",
      "Access-Control-Allow-Methods": "GET, HEAD, OPTIONS",
      "Access-Control-Allow-Headers": "Content-Type, Accept, X-Requested-With"
    }
  });
}
