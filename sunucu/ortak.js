// Ortak yardımcılar: istek kontrolü ve kasadan dosya okuma
import { VERI } from "./veri.js";

const SITE = /^(?:www\.)?hemsefer\.com$/;

// eski adres (hemdem.pages.dev ve önizleme adresleri) kullanımdan kaldırıldı: "bulunamadı"
export const eski = request => /\.pages\.dev$/.test(new URL(request.url).hostname);

export function json(body, status = 200) {
  return new Response(typeof body === "string" ? body : JSON.stringify(body), {
    status,
    headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store", "x-robots-tag": "noindex" },
  });
}

// başka sitelerden (tarayıcıyla) yapılan istekler reddedilir
export function yabanci(request) {
  const site = request.headers.get("sec-fetch-site");
  if (site && site !== "same-origin" && site !== "none") return true;
  const o = request.headers.get("origin");
  if (o) { try { if (!SITE.test(new URL(o).hostname) && new URL(o).host !== new URL(request.url).host) return true; } catch (e) { return true; } }
  return false;
}

export async function kasa(env, request, yol) {
  return env.ASSETS.fetch(new Request(new URL(VERI + "/" + yol, request.url), { method: "GET" }));
}

export const KARMA = /^[0-9a-f]{24}$/;
