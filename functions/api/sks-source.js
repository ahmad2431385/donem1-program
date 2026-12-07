export async function onRequest() {
  const upstream = await fetch("https://sks.istanbul.edu.tr/tr/yemek-listesi", {
    headers: {
      "User-Agent": "Mozilla/5.0 (compatible; HemseferMenuProxy/1.0; +https://hemsefer.com)",
      "Accept-Language": "tr-TR,tr;q=0.9,en;q=0.7",
      "Accept": "text/html,application/xhtml+xml"
    },
    redirect: "follow"
  });

  const body = await upstream.text();
  return new Response(body, {
    status: upstream.status,
    headers: {
      "Content-Type": upstream.headers.get("content-type") || "text/html; charset=utf-8",
      "Cache-Control": "no-store, max-age=0",
      "X-Hemsefer-Upstream-Status": String(upstream.status),
      "X-Hemsefer-Upstream-URL": upstream.url
    }
  });
}
