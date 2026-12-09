#!/usr/bin/env python3
"""İstanbul Üniversitesi SKS yemek menülerini gerçek tarayıcı sekmelerinden alır.

SKS'nin sekmeleri istemci tarafında çalıştığı için Playwright kullanılır.
Her öğün ayrı ayrı açılır ve takvim hücreleri DOM'dan okunur. Bir öğün
okunamazsa veya sekme değişimi doğrulanamazsa mevcut yemek.json korunur.
"""
from __future__ import annotations

import asyncio
import json
import re
from urllib.parse import quote, urlsplit
from datetime import date, datetime, timezone
from pathlib import Path

from playwright.async_api import async_playwright

URL = "https://hemsefer.com/api/sks-source?path=%2Ftr%2Fyemek-listesi"
OUT = Path("yemek.json")
MONTHS = {
    "ocak": 1, "şubat": 2, "subat": 2, "mart": 3, "nisan": 4,
    "mayıs": 5, "mayis": 5, "haziran": 6, "temmuz": 7,
    "ağustos": 8, "agustos": 8, "eylül": 9, "eylul": 9,
    "ekim": 10, "kasım": 11, "kasim": 11, "aralık": 12, "aralik": 12,
}
MEALS = {
    "breakfast": ("Kahvaltı", "Sabah", "Sabah Yemeği"),
    "lunch": ("Öğle Yemeği", "Öğle"),
    "dinner": ("Akşam Yemeği", "Akşam"),
}
CELL_SELECTORS = (
    "table td",
    "[role=gridcell]",
    ".fc-daygrid-day",
    ".calendar-day",
    ".ui-datepicker-calendar td",
)


def normal(s: str) -> str:
    return re.sub(r"\s+", " ", s.replace("\xa0", " ")).strip()


def month_from_text(text: str) -> tuple[int, int]:
    low = normal(text).casefold()
    for name, number in MONTHS.items():
        match = re.search(rf"\b{re.escape(name)}\s+(20\d{{2}})\b", low)
        if match:
            return int(match.group(1)), number
    raise RuntimeError("SKS sayfasında ay/yıl başlığı bulunamadı.")


async def month_from_controls(page, body_text: str) -> tuple[int, int]:
    month_aliases = {
        "oca": 1, "şub": 2, "sub": 2, "mar": 3, "nis": 4,
        "may": 5, "haz": 6, "tem": 7, "ağu": 8, "agu": 8,
        "eyl": 9, "eki": 10, "kas": 11, "ara": 12,
    }
    selected = []
    selects = page.locator("select")
    for i in range(await selects.count()):
        node = selects.nth(i)
        try:
            item = await node.evaluate("""el => {
              const o = el.options[el.selectedIndex];
              return o ? {value:o.value, text:o.textContent.trim()} : null;
            }""")
            if item:
                selected.append(item)
        except Exception:
            pass

    year = None
    month = None
    for item in selected:
        value = normal(str(item.get("value", "")))
        label = normal(str(item.get("text", ""))).casefold()
        year_match = re.fullmatch(r"20\d{2}", value) or re.fullmatch(r"20\d{2}", label)
        if year_match:
            year = int(value if re.fullmatch(r"20\d{2}", value) else label)
        for name, number in MONTHS.items():
            if label == name or label.startswith(name[:3]):
                month = number
                break
        if month is None and label[:3] in month_aliases:
            month = month_aliases[label[:3]]

    if year and month:
        return year, month
    return month_from_text(body_text)


def parse_cell(text: str, year: int, month: int) -> tuple[str, list[str]] | None:
    text = normal(text)
    match = re.match(r"^(\d{1,2})(?:\s+|(?=[A-Za-zÇĞİÖŞÜçğıöşü]))(.*)$", text)
    if not match:
        return None
    day = int(match.group(1))
    content = match.group(2).strip()
    if not 1 <= day <= 31 or not content:
        return None
    try:
        iso = date(year, month, day).isoformat()
    except ValueError:
        return None

    # Takvim hücresinde yemekler virgülle ayrılır. Noktalama/boş hücreler atılır.
    items = [normal(x).strip(" ,;·") for x in re.split(r"\s*,\s*", content)]
    items = [x for x in items if x and not re.fullmatch(r"\d{1,2}", x)]
    if len(items) < 2:
        return None
    return iso, items


async def select_current_month(page) -> None:
    """Takvim önceki ayda açılırsa mevcut ayı seç; seçenek yoksa dokunma."""
    today = date.today()
    month_names = {
        "ocak": 1, "şubat": 2, "subat": 2, "mart": 3, "nisan": 4,
        "mayıs": 5, "mayis": 5, "haziran": 6, "temmuz": 7,
        "ağustos": 8, "agustos": 8, "eylül": 9, "eylul": 9,
        "ekim": 10, "kasım": 11, "kasim": 11, "aralık": 12, "aralik": 12,
        "jan": 1, "feb": 2, "mar": 3, "apr": 4, "jun": 6, "jul": 7,
        "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12,
    }
    selects = page.locator("select")
    for i in range(await selects.count()):
        node = selects.nth(i)
        try:
            options = await node.locator("option").evaluate_all(
                "els => els.map(o => ({value:o.value, text:o.textContent.trim()}))"
            )
            current_month_value = None
            current_year_value = None
            month_option_count = 0
            for option in options:
                value = normal(str(option.get("value", "")))
                label = normal(str(option.get("text", ""))).casefold()
                month_number = None
                if re.fullmatch(r"(?:0?[1-9]|1[0-2])", value):
                    month_number = int(value)
                else:
                    for name, number in month_names.items():
                        if label == name or label.startswith(name):
                            month_number = number
                            break
                if month_number:
                    month_option_count += 1
                    if month_number == today.month:
                        current_month_value = value
                if value == str(today.year) or label == str(today.year):
                    current_year_value = value or label
            if current_month_value is not None and month_option_count >= 6:
                await node.select_option(value=current_month_value)
            elif current_year_value is not None:
                await node.select_option(value=current_year_value)
        except Exception:
            continue
    await page.wait_for_timeout(500)

async def visible_menu_text(page) -> str:
    # Takvim tablosu dışında aynı menü metnini içeren genel sayfa metnini de
    # kullanarak sekme değişiminin gerçekten gerçekleştiğini kontrol ederiz.
    return normal(await page.locator("body").inner_text())


async def extract_calendar(page, year: int, month: int) -> dict[str, list[str]]:
    best: dict[str, list[str]] = {}
    for selector in CELL_SELECTORS:
        locator = page.locator(selector)
        try:
            count = await locator.count()
        except Exception:
            continue
        found = {}
        for i in range(count):
            try:
                text = await locator.nth(i).inner_text(timeout=1500)
            except Exception:
                continue
            parsed = parse_cell(text, year, month)
            if parsed:
                found[parsed[0]] = parsed[1]
        if len(found) > len(best):
            best = found
    return best


async def find_tab(page, labels: tuple[str, ...]):
    # SKS menü sekmeleri her zaman standart <a>/<button> olarak işaretlenmiyor.
    # Görünür, tam metin eşleşmesini bulup tıklanabilir en yakın atasını seç.
    for label in labels:
        candidates = page.get_by_text(label, exact=True)
        try:
            count = await candidates.count()
            for i in range(count):
                item = candidates.nth(i)
                if not await item.is_visible():
                    continue
                clickable = item.locator(
                    "xpath=ancestor-or-self::*[self::a or self::button or @role='tab' or @onclick or @data-bs-toggle or @data-toggle][1]"
                )
                if await clickable.count() and await clickable.first.is_visible():
                    return clickable.first
                return item
        except Exception:
            continue
    # Son çare: aria-label/title üzerinden erişilebilir sekme araması.
    for label in labels:
        for selector in ("[role=tab]", "a", "button", "[data-bs-toggle=tab]", "[data-toggle=tab]"):
            loc = page.locator(selector).filter(has=page.locator(f'[aria-label="{label}"],[title="{label}"]'))
            try:
                for i in range(await loc.count()):
                    item = loc.nth(i)
                    if await item.is_visible():
                        return item
            except Exception:
                pass
    raise RuntimeError("SKS öğün sekmesi bulunamadı: " + " / ".join(labels))


async def main_async() -> None:
    old = json.loads(OUT.read_text(encoding="utf-8"))
    if old.get("schemaVersion") != 1 or not isinstance(old.get("dates"), list):
        raise RuntimeError("Mevcut yemek.json şeması beklenenden farklı.")

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page(locale="tr-TR", timezone_id="Europe/Istanbul")

        async def proxy_sks(route):
            original = route.request
            parsed = urlsplit(original.url)
            path = parsed.path + (("?" + parsed.query) if parsed.query else "")
            proxy_url = "https://hemsefer.com/api/sks-source?path=" + quote(path, safe="")
            response = await route.fetch(url=proxy_url, timeout=60000)
            await route.fulfill(response=response)

        await page.route("**://sks.istanbul.edu.tr/**", proxy_sks)
        await page.goto(URL, wait_until="domcontentloaded", timeout=60000)
        await page.wait_for_load_state("networkidle", timeout=30000)
        await page.wait_for_timeout(1200)

        # SKS yeni arayüzünde aylık takvim, günlük menü sayfasındaki ayrı bağlantıdan açılıyor.
        monthly_links = page.locator("a").filter(has_text=re.compile(r"Aylık Yemek Listesi", re.I))
        for i in range(await monthly_links.count()):
            link = monthly_links.nth(i)
            try:
                if await link.is_visible():
                    href = await link.get_attribute("href")
                    print("SKS aylık takvim bağlantısı:", href)
                    await link.click(timeout=10000)
                    await page.wait_for_load_state("domcontentloaded", timeout=15000)
                    await page.wait_for_load_state("networkidle", timeout=20000)
                    await page.wait_for_timeout(800)
                    break
            except Exception as exc:
                print("SKS aylık bağlantısı açılamadı:", exc)

        await select_current_month(page)
        body_text = await visible_menu_text(page)
        year, month = await month_from_controls(page, body_text)
        print(f"SKS sayfa başlığı: {await page.title()}")
        print(f"SKS URL: {page.url}")
        print(f"SKS takvim ayı: {year:04d}-{month:02d}")
        controls = await page.locator("select").evaluate_all(
            "els => els.map(s => ({id:s.id, name:s.name, value:s.value, options:Array.from(s.options).map(o => ({value:o.value,text:o.textContent.trim()}))}))"
        )
        print("SKS seçim kontrolleri:", json.dumps(controls, ensure_ascii=False)[:5000])
        raw_body_text = await page.locator("body").inner_text()
        print("SKS HAM METİN:", repr(raw_body_text[:16000]))
        probes = await page.evaluate("""() => {
          const terms = ["9 ARALIK", "SABAH", "ÖĞLE", "AKŞAM", "Günün Menüsü"];
          const out = {};
          for (const term of terms) {
            const nodes = Array.from(document.querySelectorAll("body *"))
              .filter(el => (el.innerText || "").trim().toLocaleUpperCase("tr").includes(term.toLocaleUpperCase("tr"))
                && (el.innerText || "").trim().length > 0
                && (el.innerText || "").trim().length < 3500);
            out[term] = nodes.slice(0, 4).map(el => ({
              tag: el.tagName, cls: typeof el.className === "string" ? el.className : "",
              id: el.id, text: (el.innerText || "").trim().slice(0, 900),
              html: el.outerHTML.slice(0, 1400)
            }));
          }
          return out;
        }""")
        print("SKS DOM İPUÇLARI:", json.dumps(probes, ensure_ascii=False)[:15000])
        print("SKS sayfa metni:", body_text[:6000])
        for selector in CELL_SELECTORS:
            locator = page.locator(selector)
            try:
                count = await locator.count()
                sample = []
                for i in range(min(count, 8)):
                    sample.append(normal(await locator.nth(i).inner_text(timeout=1500)))
                print(f"SKS DOM {selector}: {count} öğe; örnekler={sample}")
            except Exception as exc:
                print(f"SKS DOM {selector}: okunamadı: {exc}")
        extracted: dict[str, dict[str, list[str]]] = {}
        signatures = {}

        for key, labels in MEALS.items():
            try:
                tab = await find_tab(page, labels)
            except Exception:
                print("SKS sayfa başlığı:", await page.title())
                print("SKS güncel URL:", page.url)
                print("SKS görünen metin:", (await visible_menu_text(page))[:2500])
                raise
            before = await visible_menu_text(page)
            await tab.click(timeout=10000)
            await page.wait_for_timeout(900)
            after = await visible_menu_text(page)

            # Sekme seçili hale gelmediyse veriyi yanlış öğüne yazmayız.
            try:
                aria_selected = await tab.get_attribute("aria-selected")
                active = await tab.get_attribute("class") or ""
                selected_ok = aria_selected == "true" or "active" in active.casefold()
            except Exception:
                selected_ok = False
            if before == after and not selected_ok:
                raise RuntimeError(f"SKS {labels[0]} sekmesine tıklama menüyü değiştirmedi.")

            rows = await extract_calendar(page, year, month)
            if len(rows) < 3:
                raise RuntimeError(f"SKS {labels[0]} menüsünden yalnız {len(rows)} gün okundu; mevcut veri korundu.")
            extracted[key] = rows
            signatures[key] = tuple((d, tuple(items)) for d, items in sorted(rows.items()))
            print(f"{key}: {len(rows)} gün")

        await browser.close()

    if len(set(signatures.values())) < 2:
        raise RuntimeError("Öğün sekmeleri farklı menüler üretmedi; mevcut yemek.json korundu.")

    # Güncel ay taranıyorsa hafta içi bugünün menüsü de bulunmalı.
    # Böylece SKS boş/eksik yanıt verirse eski takvim sessizce yeniymiş gibi kalmaz.
    today = date.today()
    if (year, month) == (today.year, today.month) and today.weekday() < 5:
        if today.isoformat() not in extracted["lunch"]:
            raise RuntimeError(
                f"SKS güncel ayı döndürdü ancak bugünün öğle menüsü ({today.isoformat()}) yok; "
                "mevcut yemek.json korundu."
            )

    merged = {x["date"]: x for x in old["dates"]}
    for key, rows in extracted.items():
        for day, items in rows.items():
            entry = merged.setdefault(day, {
                "date": day,
                "meals": {"breakfast": None, "lunch": None, "dinner": None},
            })
            entry.setdefault("meals", {})
            entry["meals"][key] = {"items": items}

    result = dict(old)
    result["updatedAt"] = datetime.now(timezone.utc).date().isoformat()
    result["source"] = [{
        "name": "İstanbul Üniversitesi SKS · Otomatik aylık yemek menüsü",
        "url": URL,
        "scope": "Kahvaltı, öğle ve akşam menüleri SKS sayfasındaki ayrı sekmelerden tarayıcıyla okunur.",
    }]
    result["dates"] = [merged[k] for k in sorted(merged)]
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": "updated",
        "month": f"{year:04d}-{month:02d}",
        "dates": len(set().union(*(set(x) for x in extracted.values()))),
        "meals": {key: len(rows) for key, rows in extracted.items()},
    }, ensure_ascii=False))


if __name__ == "__main__":
    asyncio.run(main_async())
