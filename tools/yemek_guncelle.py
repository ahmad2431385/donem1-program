#!/usr/bin/env python3
"""İstanbul Üniversitesi SKS yemek menülerini gerçek tarayıcı sekmelerinden alır.

SKS'nin sekmeleri istemci tarafında çalıştığı için Playwright kullanılır.
Her öğün ayrı ayrı açılır ve takvim hücreleri DOM'dan okunur. Bir öğün
okunamazsa veya sekme değişimi doğrulanamazsa mevcut yemek.json korunur.
"""
from __future__ import annotations

import asyncio
from calendar import monthrange
import json
import re
from urllib.parse import quote, urlsplit
from datetime import date, datetime, timezone
from pathlib import Path

from playwright.async_api import TimeoutError as PlaywrightTimeout, async_playwright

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


# Tarihi sabit resmî tatiller (ay, gün): yemekhane kapalıdır, SKS menü yayımlamaz.
TATILLER = {(1, 1), (4, 23), (5, 1), (5, 19), (7, 15), (8, 30), (10, 29)}


def en_az_gun(year: int, month: int, today: date) -> int:
    """Okunması gereken en az gün: 5. SKS geçmiş günleri göstermediği için ay sonunda kalan iş günü kadar (hiç kalmadıysa 0)."""
    if (year, month) != (today.year, today.month):
        return 5
    kalan = sum(date(year, month, d).weekday() < 5 and (month, d) not in TATILLER
                for d in range(today.day, monthrange(year, month)[1] + 1))
    return min(5, kalan)


def menu_guncel(gunler, today: date) -> bool:
    """SKS bugünün ya da sonraki bir günün menüsünü veriyor mu? Tatilde bugünün menüsü olmaz ama sonraki günler yine okunur."""
    return any(g >= today.isoformat() for g in gunler)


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


async def extract_monthly_page(page) -> dict[str, dict[str, list[str]]]:
    """Yeni SKS aylık menüsündeki gün kartlarını ve üç ana öğünü okur."""
    result: dict[str, dict[str, list[str]]] = {
        "breakfast": {}, "lunch": {}, "dinner": {}, "vegan": {},
    }
    days = page.locator("article.mp-day")
    count = await days.count()
    print(f"SKS aylık menü gün kartı: {count}")
    meal_keys = {"SABAH": "breakfast", "ÖĞLE": "lunch", "AKŞAM": "dinner"}
    for i in range(count):
        day = days.nth(i)
        day_id = await day.get_attribute("id") or ""
        match = re.fullmatch(r"mp-day-(20\d{2}-\d{2}-\d{2})", day_id)
        if not match:
            continue
        day_iso = match.group(1)
        meals = day.locator(".mp-meal")
        for j in range(await meals.count()):
            meal = meals.nth(j)
            try:
                heading = normal(await meal.locator(".mp-meal__head h4").inner_text()).upper()
            except Exception:
                continue
            key = "vegan" if "VEGAN" in heading else meal_keys.get(heading)
            if not key:
                continue
            nodes = meal.locator(".mp-meal__items li")
            items = []
            for k in range(await nodes.count()):
                value = normal(await nodes.nth(k).inner_text())
                if value:
                    items.append(value)
            if items:
                result[key][day_iso] = items
    for key, rows in result.items():
        print(f"{key}: {len(rows)} gün")
    return result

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
        # vekil yanıtları tarayıcıda yalıtılmış (sandbox) açılsın diye güvenlik ilkesi taşır; güncelleyici bu ilkeyi atlar
        page = await browser.new_page(locale="tr-TR", timezone_id="Europe/Istanbul", bypass_csp=True)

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

        # SKS artık aylık menüyü ayrı bir sayfada ve article.mp-day kartlarında sunuyor.
        monthly_links = page.locator("a").filter(has_text=re.compile(r"Aylık Yemek Listesi", re.I))
        opened_monthly = False
        for i in range(await monthly_links.count()):
            link = monthly_links.nth(i)
            try:
                if await link.is_visible():
                    print("SKS aylık takvim bağlantısı:", await link.get_attribute("href"))
                    await link.click(timeout=10000)
                    await page.wait_for_load_state("domcontentloaded", timeout=15000)
                    await page.wait_for_load_state("networkidle", timeout=20000)
                    opened_monthly = True
                    break
            except Exception as exc:
                print("SKS aylık bağlantısı açılamadı:", exc)
        if not opened_monthly and await page.locator("article.mp-day").count() == 0:
            raise RuntimeError("SKS aylık yemek takvimi bağlantısı açılamadı.")
        today = date.today()
        try:
            await page.wait_for_selector("article.mp-day", timeout=30000)
        except PlaywrightTimeout:
            if en_az_gun(today.year, today.month, today) > 0:
                raise
            print("Bu ay menü yayımlanacak iş günü kalmadı; yemek.json olduğu gibi kaldı.")
            return
        await page.wait_for_timeout(400)
        body_text = await visible_menu_text(page)
        year, month = await month_from_controls(page, body_text)
        print(f"SKS aylık sayfası: {page.url}")
        print(f"SKS takvim ayı: {year:04d}-{month:02d}")
        extracted = await extract_monthly_page(page)
        # Vegan menü isteğe bağlıdır: yoksa ya da eksikse ana öğünlerin güncellenmesini durdurmaz.
        vegan = extracted.pop("vegan")
        gereken = max(1, en_az_gun(year, month, today))
        if any(len(rows) < gereken for rows in extracted.values()):
            raise RuntimeError("SKS aylık menüsünde kahvaltı/öğle/akşam verileri eksik; mevcut yemek.json korundu.")
        signatures = {key: tuple(sorted((day, tuple(items)) for day, items in rows.items()))
                      for key, rows in extracted.items()}
        if len(set(signatures.values())) < 2:
            raise RuntimeError("SKS öğün listeleri birbirinden farklı değil; mevcut yemek.json korundu.")

        await browser.close()

    # Güncel ay taranıyorsa bugünün ya da sonraki günlerin menüsü bulunmalı.
    # Böylece SKS eski bir liste verirse takvim sessizce yeniymiş gibi kalmaz.
    if (year, month) == (today.year, today.month):
        if not menu_guncel(extracted["lunch"], today):
            raise RuntimeError(
                f"SKS güncel ayı döndürdü ancak bugünün ({today.isoformat()}) ve sonrasının öğle menüsü yok; "
                "mevcut yemek.json korundu."
            )
        if today.weekday() < 5 and today.isoformat() not in extracted["lunch"]:
            print(f"Bugün ({today.isoformat()}) için menü yayımlanmamış (tatil olabilir); sonraki günler kaydedildi.")

    merged = {x["date"]: x for x in old["dates"]}
    for key, rows in extracted.items():
        for day, items in rows.items():
            entry = merged.setdefault(day, {
                "date": day,
                "meals": {"breakfast": None, "lunch": None, "dinner": None},
            })
            entry.setdefault("meals", {})
            entry["meals"][key] = {"items": items}
    # Okunan günlerin vegan menüsü yenilenir; SKS artık yayımlamıyorsa eski kayıt kalmaz.
    for day in set().union(*extracted.values()):
        if day in vegan:
            merged[day]["meals"]["vegan"] = {"items": vegan[day]}
        else:
            merged[day]["meals"].pop("vegan", None)

    result = dict(old)
    result["updatedAt"] = datetime.now(timezone.utc).date().isoformat()
    result["source"] = [{
        "name": "İstanbul Üniversitesi SKS · Otomatik aylık yemek menüsü",
        "url": "https://sks.istanbul.edu.tr/tr/yemeklistesi",
        "scope": "Kahvaltı, öğle ve akşam menüleri SKS sayfasındaki ayrı sekmelerden tarayıcıyla okunur.",
    }]
    result["dates"] = [merged[k] for k in sorted(merged)]
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": "updated",
        "month": f"{year:04d}-{month:02d}",
        "dates": len(set().union(*(set(x) for x in extracted.values()))),
        "meals": {key: len(rows) for key, rows in extracted.items()},
        "vegan": len(vegan),
    }, ensure_ascii=False))


if __name__ == "__main__":
    asyncio.run(main_async())
