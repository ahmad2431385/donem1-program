#!/usr/bin/env python3
"""İstanbul Üniversitesi SKS yemek takvimini güvenli biçimde yemek.json'a aktarır.

Kaynak yapısı değişirse ya da öğün verisi okunamazsa dosyaya dokunmaz.
Resmî sayısal kcal değeri olmadığı için otomatik veriye kalori uydurmaz.
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from playwright.sync_api import sync_playwright

URL = "https://sks.istanbul.edu.tr/tr/yemek-listesi"
OUT = Path("yemek.json")
MONTHS = {
    "ocak": 1, "şubat": 2, "subat": 2, "mart": 3, "nisan": 4,
    "mayıs": 5, "mayis": 5, "haziran": 6, "temmuz": 7,
    "ağustos": 8, "agustos": 8, "eylül": 9, "eylul": 9,
    "ekim": 10, "kasım": 11, "kasim": 11, "aralık": 12, "aralik": 12,
}
TABS = {
    "breakfast": "Kahvaltı",
    "lunch": "Öğle Yemeği",
    "dinner": "Akşam Yemeği",
}
WEEKDAYS = ("Pt", "Pzt", "Sal", "Çar", "Per", "Cum", "Cmt", "Paz")


def month_from_page(page) -> tuple[int, int]:
    text = page.locator("body").inner_text()
    match = re.search(
        r"\b(Ocak|Şubat|Subat|Mart|Nisan|Mayıs|Mayis|Haziran|Temmuz|Ağustos|Agustos|Eylül|Eylul|Ekim|Kasım|Kasim|Aralık|Aralik)\s+(20\d{2})\b",
        text, re.I
    )
    if not match:
        raise RuntimeError("Kaynak sayfada ay/yıl başlığı bulunamadı.")
    return int(match.group(2)), MONTHS[match.group(1).casefold()]


def cell_items(raw: str) -> tuple[int, list[str]] | None:
    value = re.sub(r"\s+", " ", raw).strip()
    match = re.match(r"^(\d{1,2})\s*[-.]?\s*(.*)$", value)
    if not match:
        return None
    day = int(match.group(1))
    rest = match.group(2).strip(" |·-")
    if not 1 <= day <= 31 or not rest:
        return None
    items = [re.sub(r"\s+", " ", x).strip(" ;") for x in re.split(r"\s*,\s*", rest)]
    items = [x for x in items if x]
    if len(items) < 2:
        return None
    return day, items


def extract_visible_calendar(page) -> dict[str, list[str]]:
    candidates = []
    for selector in ("table td", '[role="gridcell"]', ".fc-daygrid-day", ".calendar-day"):
        loc = page.locator(selector)
        if loc.count():
            candidates = loc.all_inner_texts()
            if candidates:
                break
    found: dict[str, list[str]] = {}
    for raw in candidates:
        parsed = cell_items(raw)
        if parsed:
            day, items = parsed
            found[f"{day:02d}"] = items
    if found:
        return found

    # Bazı sayfa görünümlerinde takvim hücreleri tablo yerine metin satırı olarak sunuluyor.
    text = page.locator("body").inner_text()
    for line in text.splitlines():
        line = line.strip()
        if re.match(r"^(?:Pt|Pzt|Sal|Çar|Per|Cum|Cmt|Paz)\s+\d{1,2}\b", line):
            parsed = cell_items(re.sub(r"^(?:Pt|Pzt|Sal|Çar|Per|Cum|Cmt|Paz)\s+", "", line))
            if parsed:
                day, items = parsed
                found[f"{day:02d}"] = items
    return found


def click_meal_tab(page, label: str) -> None:
    # Sekme bağlantıları/butonları sayfa tasarımında değişse bile yalnız görünen eşleşme tıklanır.
    candidates = page.locator("a, button, [role='tab']").filter(has_text=re.compile(rf"^{re.escape(label)}$"))
    for i in range(candidates.count()):
        item = candidates.nth(i)
        if item.is_visible():
            item.click()
            page.wait_for_timeout(350)
            return
    raise RuntimeError(f"'{label}' öğün sekmesi bulunamadı.")


def main() -> None:
    old = json.loads(OUT.read_text(encoding="utf-8"))
    if old.get("schemaVersion") != 1 or not isinstance(old.get("dates"), list):
        raise RuntimeError("Mevcut yemek.json şeması beklenenden farklı.")

    extracted: dict[str, dict] = {}
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(locale="tr-TR")
        response = page.goto(URL, wait_until="domcontentloaded", timeout=60000)
        if not response or response.status >= 400:
            raise RuntimeError(f"SKS sayfası açılamadı: HTTP {response.status if response else 'yanıt yok'}")
        page.wait_for_load_state("networkidle", timeout=30000)
        year, month = month_from_page(page)

        for key, label in TABS.items():
            click_meal_tab(page, label)
            rows = extract_visible_calendar(page)
            if not rows:
                raise RuntimeError(f"{label} sekmesinde okunabilir menü bulunamadı; eski veri korundu.")
            for day, items in rows.items():
                try:
                    date = datetime(year, month, int(day)).date().isoformat()
                except ValueError:
                    continue
                extracted.setdefault(date, {})[key] = {"items": items}
        browser.close()

    if len(extracted) < 3:
        raise RuntimeError("Kaynak doğrulaması için yeterli tarih bulunamadı; eski veri korundu.")

    merged = {x["date"]: x for x in old["dates"]}
    for date, meals in extracted.items():
        entry = merged.setdefault(date, {"date": date, "meals": {"breakfast": None, "lunch": None, "dinner": None}})
        entry.setdefault("meals", {})
        for key, new_meal in meals.items():
            previous = entry["meals"].get(key)
            # Menü değişse bile resmî kcal verisi olmayan yeni kayda tahmin taşınmaz.
            if previous and previous.get("items") == new_meal["items"] and previous.get("kcalType") == "estimate":
                new_meal.update({"kcal": previous.get("kcal"), "kcalType": "estimate"})
            entry["meals"][key] = new_meal

    result = dict(old)
    result["updatedAt"] = datetime.now(timezone.utc).date().isoformat()
    result["source"] = [
        {
            "name": "İstanbul Üniversitesi SKS · Otomatik aylık yemek menüsü",
            "url": URL,
            "scope": "Kahvaltı, öğle ve akşam sekmeleri günlük olarak kontrol edilir; kaynakta yayımlanan kayıtlar aktarılır."
        },
        *[s for s in old.get("source", []) if "EBS" in s.get("name", "")]
    ]
    result["dates"] = [merged[k] for k in sorted(merged)]
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Menü güncellendi: {len(extracted)} tarih, 3 öğün sekmesi kontrol edildi.")


if __name__ == "__main__":
    main()
