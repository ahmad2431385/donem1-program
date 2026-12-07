#!/usr/bin/env python3
"""İstanbul Üniversitesi SKS yemek menülerini güvenli biçimde yemek.json'a aktarır.

Tarayıcı/Playwright kullanmaz. SKS'nin herkese açık sayfasındaki gerçek
HTML takvimini doğrudan okur. Yapı tanınmazsa yemek.json'a dokunmaz.
"""
from __future__ import annotations

import json
import re
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

URL = "https://sks.istanbul.edu.tr/tr/yemek-listesi"
OUT = Path("yemek.json")
MONTHS = {
    "ocak": 1, "şubat": 2, "subat": 2, "mart": 3, "nisan": 4,
    "mayıs": 5, "mayis": 5, "haziran": 6, "temmuz": 7,
    "ağustos": 8, "agustos": 8, "eylül": 9, "eylul": 9,
    "ekim": 10, "kasım": 11, "kasim": 11, "aralık": 12, "aralik": 12,
}
TAB_WORDS = {
    "breakfast": ("kahvaltı", "kahvalti"),
    "lunch": ("öğle yemeği", "ogle yemegi"),
    "dinner": ("akşam yemeği", "aksam yemegi"),
}


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s.replace("\xa0", " ")).strip().casefold()


def parse_month(soup: BeautifulSoup) -> tuple[int, int]:
    text = norm(soup.get_text(" ", strip=True))
    matches = re.findall(
        r"\b(ocak|şubat|subat|mart|nisan|mayıs|mayis|haziran|temmuz|ağustos|agustos|eylül|eylul|ekim|kasım|kasim|aralık|aralik)\s+(20\d{2})\b",
        text,
    )
    if not matches:
        raise RuntimeError("SKS HTML'sinde ay/yıl başlığı bulunamadı.")
    # İlk tarih menü başlığıdır; sayfanın footer'ındaki yıllar ay bilgisi taşımaz.
    month, year = matches[0]
    return int(year), MONTHS[month]


def label_of(el) -> str:
    return norm(" ".join([
        el.get_text(" ", strip=True),
        el.get("aria-label", ""),
        el.get("title", ""),
    ]))


def find_meal_tabs(soup: BeautifulSoup) -> dict[str, object]:
    found = {}
    for key, words in TAB_WORDS.items():
        matches = []
        for el in soup.select("a,button,[role=tab],input[type=submit]"):
            label = label_of(el)
            if any(w in label for w in words):
                matches.append(el)
        if not matches:
            raise RuntimeError(f"SKS'de {key} sekmesi/bağlantısı bulunamadı.")
        found[key] = matches[0]
    return found


def get_day_and_items(cell) -> tuple[int, list[str]] | None:
    # SKS aylık takvim hücreleri tarih numarasını ve içerik metnini birlikte taşır.
    txt = re.sub(r"\s+", " ", cell.get_text(" ", strip=True).replace("\xa0", " ")).strip()
    if not txt:
        return None

    candidates = []
    for attr in ("data-date", "data-day", "data-start"):
        v = cell.get(attr)
        if v:
            candidates.append(str(v))
    for child in cell.select("[data-date],[data-day],[datetime]"):
        for attr in ("data-date", "data-day", "datetime"):
            if child.get(attr):
                candidates.append(str(child.get(attr)))

    day = None
    for raw in candidates:
        m = re.search(r"(?:20\d{2}[-/]\d{1,2}[-/](\d{1,2})|^(\d{1,2})$)", raw)
        if m:
            day = int(m.group(1) or m.group(2))
            break

    if day is None:
        # Takvim hücresinin ilk görünen sayısı, baştaki tarih etiketidir.
        m = re.match(r"^(\d{1,2})(?:\s+|(?=[A-Za-zÇĞİÖŞÜçğıöşü]))", txt)
        if not m:
            return None
        day = int(m.group(1))
        txt = txt[m.end():].strip()

    if not 1 <= day <= 31:
        return None

    # Metin içindeki tarih hücre numarasını ve tekrarlanan gün başlıklarını temizle.
    txt = re.sub(r"^\d{1,2}\s*", "", txt)
    txt = re.sub(r"\b(?:Pt|Pzt|Sal|Ça|Çar|Pe|Per|Cu|Cum|Ct|Cmt|Pz|Paz)\s*$", "", txt).strip()
    if not txt:
        return day, []

    # Hücrede çoğu kez virgülle ayrılmış menü öğeleri vardır.
    items = [re.sub(r"\s+", " ", x).strip(" ,;·") for x in re.split(r"\s*,\s*", txt)]
    items = [x for x in items if x and not re.fullmatch(r"\d{1,2}", x)]
    return day, items


def extract_calendar(soup: BeautifulSoup, year: int, month: int) -> dict[str, list[str]]:
    # Gerçek HTML takvimi farklı sürümlerde table veya calendar grid olabilir.
    selectors = (
        "table tbody tr",
        "table td",
        "[role=grid] [role=gridcell]",
        "[role=gridcell]",
        ".fc-daygrid-day",
        ".calendar-day",
        ".ui-datepicker-calendar td",
    )
    seen = {}
    for selector in selectors:
        nodes = soup.select(selector)
        if not nodes:
            continue
        found = {}
        for node in nodes:
            parsed = get_day_and_items(node)
            if not parsed:
                continue
            day, items = parsed
            if not items:
                continue
            try:
                d = date(year, month, day).isoformat()
            except ValueError:
                continue
            found[d] = items
        if len(found) > len(seen):
            seen = found
        if len(seen) >= 3:
            break

    if not seen:
        # Son çare: içerik listesi "7 ... menu" biçiminde düz metin içinde olabilir.
        for node in soup.select("li, article, .day, .event, .menu-item"):
            parsed = get_day_and_items(node)
            if not parsed:
                continue
            day, items = parsed
            if not items:
                continue
            try:
                d = date(year, month, day).isoformat()
            except ValueError:
                continue
            seen[d] = items

    return seen


def fetch_page(session: requests.Session, url: str) -> BeautifulSoup:
    response = session.get(url, timeout=45)
    response.raise_for_status()
    if not response.encoding or response.encoding.lower() in ("iso-8859-1", "ascii"):
        response.encoding = response.apparent_encoding or "utf-8"
    return BeautifulSoup(response.text, "lxml")


def discover_month_url(soup: BeautifulSoup, current: str) -> str:
    # Ay/yıl select'leri varsa mevcut ay seçimini koru; URL query'si/ay seçimi varsa linke dokunma.
    for sel in soup.select("select"):
        opts = sel.select("option")
        for opt in opts:
            val = opt.get("value")
            if not val:
                continue
            if opt.has_attr("selected"):
                return current
    return current


def main() -> None:
    old = json.loads(OUT.read_text(encoding="utf-8"))
    if old.get("schemaVersion") != 1 or not isinstance(old.get("dates"), list):
        raise RuntimeError("Mevcut yemek.json şeması beklenenden farklı.")

    session = requests.Session()
    session.headers.update({
        "User-Agent": "Mozilla/5.0 (compatible; HemseferMenuBot/1.0; +https://hemsefer.com)",
        "Accept-Language": "tr-TR,tr;q=0.9,en;q=0.7",
    })

    first = fetch_page(session, URL)
    year, month = parse_month(first)
    tabs = find_meal_tabs(first)
    extracted: dict[str, dict] = {}
    for key, tab in tabs.items():
        href = tab.get("href") if hasattr(tab, "get") else None
        if href and not href.startswith(("javascript:", "#")):
            tab_url = urljoin(URL, href)
            page_soup = fetch_page(session, tab_url)
        else:
            # Sekmeler içerik türü seçicisi ise URL aynı kalır; query parametresi varsa
            # formu göndermeden tahmin üretmeyiz. HTML içinde mevcut panel aranır.
            page_soup = first

        rows = extract_calendar(page_soup, year, month)
        if not rows:
            raise RuntimeError(f"SKS {key} menüsünde takvim verisi bulunamadı; dosya korunuyor.")
        for d, items in rows.items():
            # Bir öğün kaydında en az iki gerçek yemek öğesi beklenir.
            if len(items) < 2:
                continue
            extracted.setdefault(d, {})[key] = {"items": items}

    # En az birkaç gün ve her öğünde veri görülmeli; aksi durumda HTML parser'ı
    # yanlış sekmeye bağlanmış olabilir. Böylece boş/eksik veriler asla eski veriyi ezmez.
    if len(extracted) < 3:
        raise RuntimeError(f"Yalnız {len(extracted)} farklı tarih okundu; güvenli aktarım iptal edildi.")
    for key in TAB_WORDS:
        if not any(key in v for v in extracted.values()):
            raise RuntimeError(f"{key} öğününde hiçbir kayıt bulunamadı; mevcut veri korunuyor.")

    merged = {x["date"]: x for x in old["dates"]}
    for d, meals in extracted.items():
        entry = merged.setdefault(d, {"date": d, "meals": {"breakfast": None, "lunch": None, "dinner": None}})
        entry.setdefault("meals", {})
        for key, meal in meals.items():
            previous = entry["meals"].get(key)
            if previous and previous.get("items") == meal["items"] and previous.get("kcalType") == "estimate":
                meal["kcal"] = previous.get("kcal")
                meal["kcalType"] = "estimate"
            entry["meals"][key] = meal

    result = dict(old)
    result["updatedAt"] = datetime.now(timezone.utc).date().isoformat()
    result["source"] = [{
        "name": "İstanbul Üniversitesi SKS · Otomatik aylık yemek menüsü",
        "url": URL,
        "scope": "SKS aylık menüsünün yayımlanmış tarihli öğün kayıtları; tarayıcı gerektirmeyen HTML aktarımı."
    }]
    result["dates"] = [merged[k] for k in sorted(merged)]
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": "updated",
        "month": f"{year:04d}-{month:02d}",
        "dates": len(extracted),
        "meals": {key: sum(key in v for v in extracted.values()) for key in TAB_WORDS},
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
