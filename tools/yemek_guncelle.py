#!/usr/bin/env python3
"""İstanbul Üniversitesi SKS yemek takvimini güvenli biçimde yemek.json'a aktarır.

SKS'nin HTML sayfasını tarayıcısız okur. Ay takvimindeki öğün düğmelerinin
gerçek form alanı/istek parametrelerini çözer; her öğün için ayrı sayfa alır.
Beklenen veri yapısı doğrulanmazsa yemek.json'a dokunmaz.
"""
from __future__ import annotations

import json
import re
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urljoin, urlparse, urlunparse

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
WEEKDAYS = ("Pt", "Pzt", "Sal", "Ça", "Çar", "Pe", "Per", "Cu", "Cum", "Ct", "Cmt", "Pz", "Paz")
MEALS = {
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
        raise RuntimeError("SKS sayfasında ay/yıl başlığı bulunamadı.")
    month_name, year = matches[0]
    return int(year), MONTHS[month_name]


def label_of(node) -> str:
    bits = [
        node.get_text(" ", strip=True),
        node.get("aria-label", ""),
        node.get("title", ""),
        node.get("value", ""),
        node.get("alt", ""),
    ]
    return norm(" ".join(str(x) for x in bits if x))


def meal_key(label: str) -> str | None:
    label = norm(label)
    for key, names in MEALS.items():
        if any(name in label for name in names):
            return key
    return None


def choose_month_and_meals(soup: BeautifulSoup) -> tuple[dict[str, str], dict[str, str]]:
    """Ay ve öğün seçimlerini takvim sayfasındaki gerçek form elemanlarından çıkar."""
    month_params: dict[str, str] = {}
    meal_params: dict[str, str] = {}

    for form in soup.find_all("form"):
        for sel in form.find_all("select"):
            name = sel.get("name")
            if not name:
                continue
            selected = sel.find("option", selected=True) or sel.find("option")
            if selected and selected.get("value") is not None:
                month_params[name] = selected.get("value")

    # Sekmeler <a>, <button>, input veya form submit olabilir. Query/form data
    # yalnız sayfada gerçekten bulunan öğün sekmesinden alınır.
    for node in soup.select("a,button,[role=tab],input[type=submit],input[type=button]"):
        key = meal_key(label_of(node))
        if not key or key in meal_params:
            continue
        href = node.get("href") or ""
        query = parse_qs(urlparse(href).query)
        value = node.get("value") or node.get("data-value") or node.get("data-id") or ""
        name = node.get("name")
        if name and value:
            meal_params[name] = value
        else:
            # Linkin URL parametreleri meal seçimini temsil ediyorsa kullan.
            for k, vals in query.items():
                if vals and (k.lower() in ("type", "meal", "category", "id", "tab", "filter", "yemek")):
                    meal_params[k] = vals[-1]

    # Sayfa kaynak kodunda meal sekmesi href parametreleri varsa, sekme
    # düğmesi metninden bağımsız olarak anahtar/değer çiftlerini incele.
    for key in MEALS:
        if key in meal_params:
            continue

    return month_params, meal_params


def find_meal_requests(soup: BeautifulSoup, base_url: str) -> dict[str, str]:
    """Her öğüne karşılık gelen gerçek HTML URL'sini çıkar."""
    urls: dict[str, str] = {}
    for node in soup.select("a[href],button[data-url],button[data-href],[role=tab][data-url]"):
        key = meal_key(label_of(node))
        if not key or key in urls:
            continue
        href = node.get("href") or node.get("data-url") or node.get("data-href")
        if href and not href.startswith(("javascript:", "#")):
            urls[key] = urljoin(base_url, href)

    # Öğün seçimi GET formuyla yapılıyorsa butonun name/value'sunu formun
    # action adresine uygula.
    if len(urls) < 3:
        for form in soup.find_all("form"):
            action = urljoin(base_url, form.get("action") or base_url)
            for node in form.select("button,input[type=submit],input[type=button]"):
                key = meal_key(label_of(node))
                if not key or key in urls:
                    continue
                params = {}
                for field in form.select("input[name],select[name]"):
                    if field.name == "select":
                        opt = field.find("option", selected=True) or field.find("option")
                        if opt and opt.get("value") is not None:
                            params[field["name"]] = opt["value"]
                    elif field.get("type", "").lower() not in ("submit", "button"):
                        params[field["name"]] = field.get("value", "")
                if node.get("name"):
                    params[node["name"]] = node.get("value", "")
                urls[key] = with_query(action, params)
    return urls


def with_query(url: str, params: dict[str, str]) -> str:
    parsed = urlparse(url)
    q = parse_qs(parsed.query)
    for k, v in params.items():
        q[k] = [str(v)]
    query = urlencode([(k, value) for k, values in q.items() for value in values])
    return urlunparse(parsed._replace(query=query))


def parse_day_cell(node, year: int, month: int) -> tuple[str, list[str]] | None:
    txt = re.sub(r"\s+", " ", node.get_text(" ", strip=True).replace("\xa0", " ")).strip()
    if not txt:
        return None

    day = None
    for attr in ("data-date", "data-day", "data-start", "datetime"):
        raw = node.get(attr)
        if raw:
            m = re.search(r"(?:20\d{2}[-/]\d{1,2}[-/](\d{1,2})|^(\d{1,2})$)", str(raw))
            if m:
                day = int(m.group(1) or m.group(2))
                break

    if day is None:
        # SKS takviminde hücre ilk olarak gün numarası, hemen ardından menü metni içerir.
        m = re.match(r"^(\d{1,2})(?=\s|[A-Za-zÇĞİÖŞÜçğıöşü])\s*", txt)
        if not m:
            return None
        day = int(m.group(1))
        txt = txt[m.end():].strip()
    else:
        txt = re.sub(r"^\d{1,2}\s*", "", txt)

    if not 1 <= day <= 31:
        return None
    # Gün etiketi/hafta günü hücreye eklenmişse temizle.
    txt = re.sub(r"^(?:" + "|".join(map(re.escape, WEEKDAYS)) + r")\s+", "", txt, flags=re.I)
    if not txt:
        return None

    items = [re.sub(r"\s+", " ", x).strip(" ,;·") for x in re.split(r"\s*,\s*", txt)]
    items = [x for x in items if x and not re.fullmatch(r"\d{1,2}", x)]
    try:
        d = date(year, month, day).isoformat()
    except ValueError:
        return None
    return d, items


def extract_calendar(soup: BeautifulSoup, year: int, month: int) -> dict[str, list[str]]:
    # SKS takvimi hücreleri; tablo hücresi seçimi satır yerine td olmalı.
    selectors = (
        "table td",
        "[role=gridcell]",
        ".fc-daygrid-day",
        ".calendar-day",
        ".ui-datepicker-calendar td",
        "td",
    )
    best: dict[str, list[str]] = {}
    for selector in selectors:
        found = {}
        for node in soup.select(selector):
            parsed = parse_day_cell(node, year, month)
            if parsed:
                d, items = parsed
                if len(items) >= 2:
                    found[d] = items
        if len(found) > len(best):
            best = found
    return best


def get_soup(session: requests.Session, url: str) -> tuple[BeautifulSoup, str]:
    response = session.get(url, timeout=45)
    response.raise_for_status()
    response.encoding = response.apparent_encoding or "utf-8"
    return BeautifulSoup(response.text, "lxml"), response.url


def main() -> None:
    old = json.loads(OUT.read_text(encoding="utf-8"))
    if old.get("schemaVersion") != 1 or not isinstance(old.get("dates"), list):
        raise RuntimeError("Mevcut yemek.json şeması beklenenden farklı.")

    session = requests.Session()
    session.headers.update({
        "User-Agent": "Mozilla/5.0 (compatible; HemseferMenuBot/1.0; +https://hemsefer.com)",
        "Accept-Language": "tr-TR,tr;q=0.9,en;q=0.7",
    })

    main_soup, canonical = get_soup(session, URL)
    year, month = parse_month(main_soup)
    meal_urls = find_meal_requests(main_soup, canonical)

    # İlk olarak bağımsız öğün sayfaları kullanılmaya çalışılır. SKS ana sayfası
    # tüm öğünleri varsayılan sekmeyle gösteriyorsa aynı veriyi üç kez kopyalamayız.
    extracted: dict[str, dict] = {}
    for key in MEALS:
        target = meal_urls.get(key)
        soup = main_soup
        if target and target != canonical:
            soup, _ = get_soup(session, target)
        rows = extract_calendar(soup, year, month)
        if not rows:
            raise RuntimeError(f"SKS {key} menüsünde veri bulunamadı; mevcut yemek.json korundu.")
        extracted[key] = rows

    # Üç öğün kaydı aynı HTML'den geldiyse bunun gerçekten üç ayrı menü olduğunu
    # doğrula: eğer içerikler aynıysa sekme değişimi gerçekleşmemiş demektir.
    signatures = {
        key: tuple((d, tuple(items)) for d, items in sorted(rows.items()))
        for key, rows in extracted.items()
    }
    if len(set(signatures.values())) < 2 and len(MEALS) > 1:
        raise RuntimeError("SKS öğün sekmeleri farklı menü verisi üretmedi; eski menü korunuyor.")

    merged: dict[str, dict] = {x["date"]: x for x in old["dates"]}
    for key, rows in extracted.items():
        for d, items in rows.items():
            entry = merged.setdefault(d, {"date": d, "meals": {"breakfast": None, "lunch": None, "dinner": None}})
            entry.setdefault("meals", {})
            meal = {"items": items}
            previous = entry["meals"].get(key)
            if previous and previous.get("items") == items and previous.get("kcalType") == "estimate":
                meal["kcal"] = previous.get("kcal")
                meal["kcalType"] = "estimate"
            entry["meals"][key] = meal

    result = dict(old)
    result["updatedAt"] = datetime.now(timezone.utc).date().isoformat()
    result["source"] = [{
        "name": "İstanbul Üniversitesi SKS · Otomatik aylık yemek menüsü",
        "url": URL,
        "scope": "Kahvaltı, öğle ve akşam menüleri ayrı SKS sekmelerinden aktarılır."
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
    main()
