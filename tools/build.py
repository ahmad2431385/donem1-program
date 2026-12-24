"""Build data.json for the personal schedule page from the four source files."""
import argparse, csv, datetime as dt, hashlib, io, json, os, re, sys
import openpyxl
from multi.common import BIYOKIMYA_YER

AP = argparse.ArgumentParser(description="Dönem 1 kişisel program verisini üretir")
AP.add_argument("--data", default="/home/claude/data", help="ders.xlsx, uyg.xlsx, ogrenci.xlsx, amfi.json (yoksa amfi.csv) (+ isteğe bağlı pdo.xlsx, secmeli.csv)")
AP.add_argument("--prev", default=None, help="önceki data.json (değişiklik karşılaştırması için)")
AP.add_argument("--out", default="/home/claude/build/data.json")
ARGS = AP.parse_args()
DATA, OUT = ARGS.data, ARGS.out
TZ = dt.timezone(dt.timedelta(hours=3))
WARN = []   # derlemeyi durdurmayan kaynak sorunları (iş akışı günlüğüne yazılır)

TR_MONTHS = {"ocak": 1, "şubat": 2, "mart": 3, "nisan": 4, "mayıs": 5, "haziran": 6,
             "temmuz": 7, "ağustos": 8, "eylül": 9, "ekim": 10, "kasım": 11, "aralık": 12}
EN_MONTHS = {m.lower(): i for i, m in enumerate(
    ["January", "February", "March", "April", "May", "June", "July", "August",
     "September", "October", "November", "December"], 1)}


def low(s):
    return s.replace("I", "ı").replace("İ", "i").lower()


def parse_date(v):
    if isinstance(v, dt.datetime):
        d = v.date()
    elif isinstance(v, dt.date):
        d = v
    elif isinstance(v, str):
        m = re.match(r"\s*(\d{1,2})\s+([^\s\d]+)\s+(\d{4})", v)
        if not m:
            return None
        mon = low(m.group(2))
        mm = TR_MONTHS.get(mon) or EN_MONTHS.get(mon)
        if not mm:
            return None
        d = dt.date(int(m.group(3)), mm, int(m.group(1)))
    else:
        return None
    # Kaynaklardaki yıl yazım hataları (ör. "30 Kasım 2027", "21 Mayıs 2026"): tarih her zaman 2026–2027 eğitim
    # yılına yerleştirilir (Ağustos–Aralık 2026, Ocak–Temmuz 2027); Dönem 2–5 derleyicisiyle aynı kural.
    y = 2026 if d.month >= 8 else 2027
    if d.year != y:
        try:
            d = d.replace(year=y)
        except ValueError:  # 29 Şubat
            return None
    return d


def parse_time(v):
    if isinstance(v, dt.time):
        return f"{v.hour:02d}:{v.minute:02d}"
    if isinstance(v, dt.datetime):
        return f"{v.hour:02d}:{v.minute:02d}"
    if isinstance(v, str):
        m = re.search(r"(\d{1,2})[.:](\d{2})", v)
        if m:
            return f"{int(m.group(1)):02d}:{m.group(2)}"
    return None


def time_range(s):
    m = re.findall(r"(\d{1,2})[.:](\d{2})", str(s))
    if len(m) >= 2:
        return f"{int(m[0][0]):02d}:{m[0][1]}", f"{int(m[1][0]):02d}:{m[1][1]}"
    return None, None


def tr_title(s):
    out=[]
    for w in clean(s).split(" "):
        if not w: continue
        lw=low(w)
        if lw in ("ve","ile"):
            out.append(lw); continue
        if re.fullmatch(r"[IVX]+", up(w)):   # Roma rakamı: "ROOM IV" -> "Room IV"
            out.append(up(w)); continue
        f=w[0]; rest=low(w[1:])
        out.append(f+rest)
    return " ".join(out).replace("Iıı","III").replace("Iii","III").replace("Ii ","II ")


def clean(s):
    return re.sub(r"\s+", " ", str(s or "")).strip()


def up(s):
    return clean(s).replace("i", "İ").replace("ı", "I").upper()


# ---------------- Students (numbers -> group, subgroup; no names) ----------------
def students():
    ws = openpyxl.load_workbook(f"{DATA}/ogrenci.xlsx").active
    out, g, a = {}, None, None
    for r in ws.iter_rows(min_row=2, values_only=True):
        if r[0]:
            g = clean(r[0]).upper()
        if r[1]:
            a = clean(r[1]).upper()
        no = clean(r[2])
        if isinstance(r[2], float):
            no = str(int(r[2]))
        no = re.sub(r"\.0$", "", no)
        if no and re.fullmatch(r"\d{6,12}", no):
            out[no] = [g, a]
    return out


# ---------------- Ders programı ----------------
WEEKDAYS = {"PAZARTESİ": 0, "SALI": 1, "ÇARŞAMBA": 2, "PERŞEMBE": 3, "CUMA": 4}


def mentioned_groups(title):
    """Başlıkta belirli gruplar anılıyorsa D1 grup hücresi biçiminde döndürür: 'A-B GRUBU' -> 'AB', '(PDÖ-G2 Grubu)' -> 'pdo:G2'.
    Tek harfli ve parantezsiz anmalar ('B grubu vitaminler' gibi) ders konusu olabileceği için sayılmaz."""
    T = up(title)
    m = re.search(r"PDÖ\s*-?\s*([A-H][1-9])\s+GRUBU", T)
    if m:
        return "pdo:" + m.group(1)
    m = re.search(r"\(\s*([A-H](?:\s*[-,/]\s*[A-H])*)\s+GRUBU\s*\)", T) or re.search(r"(?<![A-ZÇĞİÖŞÜ])([A-H](?:\s*-\s*[A-H])+)\s+GRUBU\b", T)
    return "".join(sorted(set(re.findall(r"[A-H]", m.group(1))))) if m else None


def ders():
    ws = openpyxl.load_workbook(f"{DATA}/ders.xlsx").active
    events, weekly = [], []
    for r in ws.iter_rows(min_row=2, values_only=True):
        if not any(r[:7]):
            continue
        _, b, c, d, e, f, g = r[:7]
        title = clean(e)
        if not title:
            continue
        s, t = parse_time(c), parse_time(d)
        konu, hoca = title, ""
        if " / " in title or "/" in title:
            parts = re.split(r"\s*/\s*", title, maxsplit=1)
            # only treat the right side as a lecturer if it looks like a name/title
            if len(parts) == 2 and re.search(r"(Dr\.|Prof|Doç|Öğr|Uzm|Gör)", parts[1]):
                konu, hoca = parts
        dilim, ad = "", ""
        if f:
            fp = re.split(r"\s*/\s*", clean(f), maxsplit=1)
            dilim = fp[0]
            ad = fp[1] if len(fp) > 1 else ""
        yer = clean(g)
        if isinstance(b, str) and b.upper().startswith("HER HAFTA"):
            wd = WEEKDAYS.get(b.upper().replace("HER HAFTA", "").strip())
            wp = re.split(r"\s*/\s*", title, maxsplit=1)
            weekly.append({"wd": wd, "s": s, "e": t, "t": wp[0], "h": wp[1] if len(wp) > 1 else "", "y": yer})
            continue
        day = parse_date(b)
        if not day:
            continue
        ev = {"d": day.isoformat(), "s": s, "e": t, "t": konu, "h": hoca, "dl": dilim, "ad": ad, "y": yer}
        g = mentioned_groups(konu)
        if g:  # yalnız anılan grubun öğrencileri görür
            ev["g"] = g
        events.append(ev)
    return events, weekly


# ---------------- Uygulama tablosu ----------------
PLACES = [
    ("temel yaşam", "Simülasyon Merkezi – Hulusi Behçet Kütüphanesi Giriş Kat, Salon 1"),
    ("yaralı taşıma", "Simülasyon Merkezi – Hulusi Behçet Kütüphanesi Giriş Kat, Salon 2"),
    ("kırık", "Nöroloji Bilimleri Binası, Ortopedi AD 4. kat"),
    ("mikroskop", "Histoloji AD Uygulama Salonu – Temel Bilimler -2. kat"),
    ("biyoloji", "Temel Bilimler Binası, Tıbbi Biyoloji Pratik Salonu – Kat 2"),
    ("histoloji", "Temel Bilimler -2. kat"),
    ("biyokimya", BIYOKIMYA_YER),   # fakültenin tablosunda "3. kat" yazıyor, doğrusu 2. kat (multi/common.py)
    ("mikrobiyoloji", "Temel Bilimler Binası, Mikrobiyoloji Laboratuvarı – Kat 1"),
    ("fizyoloji", "Temel Bilimler -1. kat"),
    ("biyofizik", "Temel Bilimler -1. kat"),
    ("anatomi", "Anatomi AD girişi uygulama salonu"),
    ("iletişim", "Simülasyon Merkezi – Hulusi Behçet Kütüphanesi"),
    ("nabız", "Simülasyon Merkezi – Hulusi Behçet Kütüphanesi Giriş Kat, Salon 2"),
    ("dikiş", "Simülasyon Merkezi – Hulusi Behçet Kütüphanesi Giriş Kat, Salon 1"),
    ("enjeksiyon", "Simülasyon Merkezi – Hulusi Behçet Kütüphanesi Giriş Kat"),
    ("münazara", "Simülasyon Merkezi – Hulusi Behçet Kütüphanesi Giriş Kat"),
]


def place_for(name):
    """Uygulamanın adına göre yeri. Anahtar kelimenin başında harf olmamalı: "mikrobiyoloji" içindeki "biyoloji"
    Tıbbi Biyoloji salonuna eşlenmesin (17 Aralık 2026: Mikrobiyoloji uygulaması Tıbbi Biyoloji salonunda görünüyordu)."""
    n = low(name)
    for k, p in PLACES:
        if re.search(r"(?<![a-zçğıöşü])" + re.escape(k), n):
            return p
    return "Amfi programına bak"


def split_header(h):
    h = clean(h)
    m = re.match(r"^(.*?)\s*\((.*)\)\s*$", h)
    if m and m.group(1):
        return m.group(1).strip(), m.group(2).strip()
    if m and not m.group(1):  # header that is only "(Dr. ...)" -> Şimdi Burada in Hücre
        return "Şimdi ve Burada", m.group(2).strip()
    return h, ""


def uygulama():
    ws = openpyxl.load_workbook(f"{DATA}/uyg.xlsx").active
    rows = list(ws.iter_rows(values_only=True))
    out, header, dilim, last_title = [], None, "", ""
    for i, r in enumerate(rows):
        a = clean(r[0])
        if a and "DİLİMİ" in a.upper() and not any(clean(x) for x in r[2:6]):
            last_title = tr_title(a)
            header = None   # yeni dilim: önceki tablonun başlığı burada geçerli değil
            continue
        if low(a).startswith("uygulama tarihi"):
            header = [clean(x) for x in r]
            # bazı tablolarda başlık iki satırdır: sütunun adı üst satırda, alt satırda yalnız hoca ya da hiçbir şey
            # yazar (ör. Hücre Dilimi: "Beslenme", "Şimdi Burada"). O sütunların adı üst satırdan alınır.
            top = rows[i - 1] if i > 0 else ()
            for ci in range(2, len(header)):
                t = clean(top[ci]) if ci < len(top) else ""
                if t and (not header[ci] or header[ci].startswith("(")) and "DİLİMİ" not in t.upper():
                    header[ci] = t if not header[ci] or "(" in t else f"{t} {header[ci]}"
            dilim = last_title
            continue
        if low(a).startswith("uygulama sayısı"):
            header = None
            continue
        d = parse_date(r[0])
        if not header:
            # Tablosuz dilim (ör. Hayatın Evreleri): yalnız tarih ve saat yazılı satır = tüm sınıfın uygulaması
            if d and last_title and clean(r[1]) and not any(clean(x) for x in r[2:]):
                s, e = time_range(r[1])
                name = re.sub(r"\s*Dilimi\s*$", "", last_title)
                out.append({"d": d.isoformat(), "s": s, "e": e, "n": name, "hoca": "", "g": "*",
                            "y": place_for(name), "dl": last_title})
                WARN.append(f"uyg.xlsx satır {i+1}: {last_title} tablosuz oturum {d} {s}-{e} tüm sınıfa eklendi")
            elif d:
                WARN.append(f"uyg.xlsx satır {i+1}: tarihli satır bir tabloya ait değil, atlandı: {[clean(x)[:20] for x in r[:6]]}")
            continue
        s, e = time_range(r[1]) if d else (None, None)
        for ci in range(2, len(header)):
            val = clean(r[ci]) if ci < len(r) else ""
            h = header[ci]
            if not val or not h or low(h) == "saat":
                continue
            if isinstance(r[ci], dt.datetime):
                # Hareket dilimi: anatomi tarihleri kendi sütununda (saati iki sütun sağda) ve tablonun
                # diğer sütunları bittikten sonra da sürer (ilk sütunu boş satırlar)
                ad = parse_date(r[ci])
                ts, te = time_range(r[ci + 2] if ci + 2 < len(r) else "")
                out.append({"d": ad.isoformat(), "s": ts, "e": te, "n": "Anatomi",
                            "hoca": "", "g": "*", "y": place_for("anatomi"), "dl": dilim})
                continue
            if not d:
                WARN.append(f"uyg.xlsx satır {i+1} sütun {ci+1}: tarihsiz satırda grup hücresi ({val[:20]}), atlandı")
                continue
            name, hoca = split_header(h)
            name = name.replace("Şimdi Burada", "Şimdi ve Burada").replace(" Ve ", " ve ")
            out.append({"d": d.isoformat(), "s": s, "e": e, "n": name, "hoca": hoca,
                        "g": val, "y": place_for(name), "dl": dilim})
    return out


# ---------------- Haftalık amfi programı (Dönem 1 Türkçe satırları) ----------------
def amfi():
    """Haftalık amfi programı: bütün sayfaları (amfi.json: ana amfiler, Dahili Bilimler derslikleri, Simülasyon Merkezi …;
    yoksa yalnız ilk sayfa, amfi.csv). Okuyucu Dönem 2–5 ile ortaktır (tools/multi/common.py)."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from multi.common import amfi_rows
    f = f"{DATA}/amfi.json"
    if os.path.exists(f):
        src = json.load(open(f, encoding="utf-8"))
    else:
        text = open(f"{DATA}/amfi.csv", encoding="utf-8-sig").read()
        if text.startswith("## Sheet name:"):
            text = text.split("\n", 1)[1]
        src = list(csv.reader(io.StringIO(text)))
    week, rows = amfi_rows(src, 1, warn=WARN)
    out = []
    for a in rows:
        room = a["r"]
        x = {"d": a["d"], "s": a["s"], "e": a["e"], "r": tr_title(room) if room == up(room) else room, "t": a["t"],
             "g": a["g"][0] if a["g"] else None}
        # PDÖ telafi alt grubu ('DÖNEM 1 - A 1 PDÖ UYGULAMA' = uygulama tablosundaki 'Telafi a1 Grubu'): bütün Türkçe
        # programın ders salonu sanılmasın diye alt grubuyla işaretlenir; salonu yalnız o PDÖ oturumuna yazılır
        m = re.search(r"(?<![A-ZÇĞİÖŞÜ])([A-H])\s*-?\s*([1-9])\s*-?\s*PD[ÖO]", up(a["t"]))
        if m and not x["g"]:
            x["sub"] = [low(m.group(1)) + m.group(2)]
        out.append(x)
    return week, out


MONTHS_TR = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]


# ---------------- PDÖ alt grupları (tutor + salon) ----------------
def pdo():
    import os
    f = f"{DATA}/pdo.xlsx"
    if not os.path.exists(f):
        return {}, {}
    ws = openpyxl.load_workbook(f).active
    groups, members = {}, {}
    sessions, sub, dilim = [], None, "Yaşamın Moleküler Temelleri Dilimi"
    for r in ws.iter_rows(min_row=1, values_only=True):
        b = clean(r[1]); no = clean(r[2])
        if low(b) == "grup":
            sessions = []
            for v in r[5:9]:
                if not v: continue
                d = parse_date(clean(v)); st, en = time_range(v)
                if d: sessions.append({"d": d.isoformat(), "s": st, "e": en})
            continue
        if b and re.fullmatch(r"[a-hA-H]\d", b):
            sub = b.upper()
            raw = [clean(x) for x in str(r[5] or "").split("\n") if clean(x)]
            groups[sub] = {"tutor": raw[0] if raw else "", "room": " ".join(raw[1:]), "ses": sessions}
        if sub and re.fullmatch(r"\d{6,12}", no.replace(".0", "")):
            members[no.replace(".0", "")] = sub
    return groups, members


SEC_NOTE = None


def en_title_basit(t):
    """İngilizce ders adı: kelime başları büyük (Türkçe ı/İ dönüşümü yapılmaz), bağlaçlar küçük."""
    w = re.sub(r"\s+", " ", str(t).strip()).lower().split(" ")
    kucuk = {"of", "in", "the", "and", "for", "to", "on", "a", "an", "with", "at", "by"}
    return " ".join(x if (i and x in kucuk) else x[:1].upper() + x[1:] for i, x in enumerate(w))


def secmeli():
    """Elective amfi list. secmeli.xlsx (faculty table) preferred; secmeli.json accepted as a fallback."""
    fx = f"{DATA}/secmeli.xlsx"
    if os.path.exists(fx):
        ws = openpyxl.load_workbook(fx).active
        rows = list(ws.iter_rows(values_only=True))
        hdr_i = next(i for i, r in enumerate(rows) if low(clean(r[0])).startswith("dersin adı"))
        hdr = rows[hdr_i]
        date_cols = [(ci, parse_date(v)) for ci, v in enumerate(hdr) if parse_date(v)]
        hl = [low(clean(h)) for h in hdr]
        col = lambda key: next(i for i, h in enumerate(hl) if h.startswith(key))
        c_t, c_y, c_info, c_d1 = col("saati"), col("amfisi"), col("bilgi"), col("dönem1")
        # Dönem 2 ve 3 kontenjanı sütunları (aynı liste Dönem 1–3 için ortaktır)
        c_dn = {n: next((i for i, h in enumerate(hl) if re.sub(r"\s+", "", h).startswith(f"dönem{n}")), None) for n in (2, 3)}
        global SEC_NOTE
        SEC_NOTE = " ".join(clean(r[0]) for r in rows[:hdr_i] if r and r[0]).strip()
        out, slot, en = [], (None, None), False
        for r in rows[hdr_i + 1:]:
            name = clean(r[0])
            if not name:
                continue
            if low(name).startswith("ingilizce tıp") or low(name).startswith("i̇ngilizce tıp") or "İNGİLİZCE TIP" == name.upper().strip():
                en, slot = True, (None, None)   # İngilizce Tıp bölümü: dersleri "en" işaretiyle okunur (yalnız İngilizce Tıp dönemlerine)
                continue
            if r[c_t]:
                slot = time_range(r[c_t])
            ex = {}
            for ci, d in date_cols:
                if r[ci]:
                    ex[d.isoformat()] = clean(r[ci])
            fix = lambda t: (t.replace("Mındfulness/bilinçli", "Mindfulness / Bilinçli").replace("Araştırmanınetik", "Araştırmanın Etik")
                             .replace("Yüsek", "Yüksek").replace("Dna'dan", "DNA'dan").replace(" Ad ", " AD ").replace("Ftr ", "FTR ")
                             .replace("-fasiyal", " – Fasiyal").replace(" : ", ": "))
            out.append({"ad": en_title_basit(name) if en else fix(tr_title(name)), "hoca": tr_title(clean(r[1])), "s": slot[0], "e": slot[1],
                        "yer": fix(tr_title(clean(r[c_y]))), "bilgi": clean(r[c_info]).capitalize() if r[c_info] else "",
                        "d1": low(clean(r[c_d1])) == "var", "ex": ex,
                        **{f"d{n}": low(clean(r[c])) == "var" for n, c in c_dn.items() if c is not None}, **({"en": True} if en else {})})
        out.sort(key=lambda x: (x["s"] or "", x["ad"]))
        for x in out:
            slug = re.sub(r"[^a-z0-9]+", "-", low(x["ad"]).translate(str.maketrans("çğıöşüâî", "cgiosuai"))).strip("-")[:40]
            x["id"] = f"{(x['s'] or '').replace(':', '')}-{slug}"
        return out
    f = f"{DATA}/secmeli.json"
    if os.path.exists(f):
        return json.load(open(f, encoding="utf-8"))
    return None


# ---------------- change detection ----------------
def sig_sets(data, today):
    """Map key -> value text for things a student would care about, only for today and later."""
    out = {}
    for e in data.get("events", []):
        if e["d"] < today or re.match(r"(ÖĞLE ARASI|SERBEST)", e["t"]):
            continue
        out[("ders", e["d"], e["s"])] = {"txt": e["t"], "y": e.get("y", ""), "e": e["e"], "g": e.get("g") or "*"}
    for u in data.get("uyg", []):
        if u["d"] < today:
            continue
        k = ("uyg", u["d"], u["s"], u["n"])
        out[k] = {"txt": f'{u["n"]} ({u["g"]} grubu)', "g": u["g"], "e": u["e"], "y": u["y"]}
    for x in data.get("secmeli", []) or []:
        for d, note in (x.get("ex") or {}).items():
            if d >= today:
                out[("sec", d, x["s"], x["id"])] = {"txt": f'{x["ad"]}: {note}', "g": "sec:" + x["id"], "e": x["e"], "y": x["yer"]}
    # PDÖ oturumları (Yaşamın Moleküler Temelleri): her PDÖ grubunun kendi gün/saat/salon/eğiticisi
    for p, grp in (data.get("pdoGroups") or {}).items():
        for ss in grp.get("ses", []):
            if ss["d"] >= today:
                out[("pdo", ss["d"], ss["s"], p)] = {"txt": f'PDÖ ({p} grubu) · {grp.get("tutor", "")}'.rstrip(" ·"),
                                                     "g": "pdo:" + p, "e": ss["e"], "y": grp.get("room", "")}
    am_days = {a["d"] for a in data.get("amfi", [])}
    for a in data.get("amfi", []):
        if a["d"] < today:
            continue
        k = ("amfi", a["d"], a["s"], a["t"][:60])
        if k in out:   # aynı satır birden çok salonda (ör. Simülasyon Merkezi Salon 1 ve 2): salonlar birlikte karşılaştırılır
            out[k]["y"] = ", ".join(sorted(set(out[k]["y"].split(", ")) | {a["r"]}))
            continue
        out[k] = {"txt": a["t"], "g": a["g"] or "*", "e": a["e"], "y": a["r"]}
    return out, am_days


def diff(prev, new, now):
    today = now.strftime("%Y-%m-%d")
    A, adays = sig_sets(prev, today)
    B, bdays = sig_sets(new, today)
    both_days = adays & bdays
    ch = []
    stamp = now.strftime("%Y-%m-%d %H:%M")
    for k in sorted(set(A) | set(B)):
        kind, d, s = k[0], k[1], k[2]
        if kind == "sec" and not prev.get("secmeli"):
            continue  # first time the elective list appears: nothing has "changed"
        if kind == "pdo" and not prev.get("pdoGroups"):
            continue  # PDÖ listesi ilk kez geliyorsa "değişiklik" sayılmaz
        if kind == "amfi" and d not in both_days:
            continue  # a new weekly amfi sheet is not a "change"
        a, b = A.get(k), B.get(k)
        if a == b:
            continue
        if a and b:
            typ = "mod"
        elif b:
            typ = "add"
        else:
            typ = "del"
        groups = sorted({x["g"] for x in (a, b) if x})
        ch.append({"at": stamp, "src": kind, "type": typ, "d": d, "s": s,
                   "e": (b or a)["e"], "g": groups,
                   "old": a and {"t": a["txt"], "y": a.get("y", ""), "e": a["e"]},
                   "new": b and {"t": b["txt"], "y": b.get("y", ""), "e": b["e"]}})
    # collapse a removal + addition in the same slot (e.g. a lecture renamed) into one "mod"
    return ch


def _mins(x):
    return int(x[:2]) * 60 + int(x[3:]) if x else None


def anatomi_birlestir(ev, uy):
    """Hareket dilimi anatomi uygulaması hem ders programında ('Anatomi Uygulama 3 / 21') hem uygulama tablosunda yazılı.
    Öğrenci aynı oturumu iki kez görmesin: ders programı satırı kalır (sıra numarasıyla), uygulama olarak gösterilir,
    yeri uygulama tablosundan alınır; iki belgede saat farklıysa satıra not düşülür."""
    keep, n_tab = [], 0
    for u in uy:
        if not (u["n"] == "Anatomi" and u["g"] == "*"):
            keep.append(u)
            continue
        n_tab += 1
        a, b = _mins(u["s"]), _mins(u["e"])
        hits = [e for e in ev if e["d"] == u["d"] and "ANATOM" in e["t"].upper().replace("i", "İ") and "UYGULAMA" in e["t"].upper()
                and e["s"] and e["e"] and a is not None and b is not None and _mins(e["s"]) < b and _mins(e["e"]) > a]
        if not hits:
            keep.append(u)
            WARN.append(f"anatomi {u['d']} {u['s']}: ders programında yok, uygulama tablosundan eklendi")
            continue
        for e in hits:
            e["k"] = "uyg"
            e["uy"] = u["y"]
            if (e["s"], e["e"]) != (u["s"], u["e"]):
                e["not"] = f"Uygulama tablosunda saat {u['s']}–{u['e']} yazıyor"
                WARN.append(f"anatomi {u['d']}: ders programı {e['s']}-{e['e']}, uygulama tablosu {u['s']}-{u['e']}")
    n_ders = sum(1 for e in ev if re.search(r"ANATOM.*UYGULAMA\s*\d+\s*/\s*\d+", e["t"].upper().replace("i", "İ")))
    if n_tab and n_ders != n_tab:
        WARN.append(f"anatomi: ders programında {n_ders}, uygulama tablosunda {n_tab} oturum")
    return keep


def main():
    now = dt.datetime.now(TZ)
    prev = json.load(open(ARGS.prev, encoding="utf-8")) if ARGS.prev and os.path.exists(ARGS.prev) else None
    st = students()
    ev, weekly = ders()
    uy = anatomi_birlestir(ev, uygulama())
    week, am = amfi()
    pg, pm = pdo()
    prev_sk = {}
    if not pg and prev:
        pg, pm = prev.get("pdoGroups", {}), prev.get("pdo", {})
        prev_sk = prev.get("sk", {})
    sec = secmeli()
    sec_note = SEC_NOTE
    sec_en = None
    if sec is not None:   # İngilizce Tıp bölümündeki dersler ayrı tutulur: Türkçe Tıp listesi değişmez
        sec, sec_en = [x for x in sec if not x.get("en")], [x for x in sec if x.get("en")]
    if sec is None and prev:
        sec, sec_note, sec_en = prev.get("secmeli"), prev.get("secNot"), prev.get("secmeliEn")
    data = {"amfiWeek": week, "students": st, "events": ev, "weekly": weekly, "uyg": uy,
            "amfi": am, "pdoGroups": pg, "pdo": pm, "secmeli": sec or [], "secmeliEn": sec_en or [], "secNot": sec_note or ""}
    content_hash = hashlib.sha256(json.dumps({k: v for k, v in data.items() if k not in ("students", "pdo")}, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]
    changes = list(prev.get("changes", [])) if prev else []
    today = now.strftime("%Y-%m-%d")
    if prev and prev.get("hash") != content_hash:
        # Geçmiş günlere ait değişiklikler (ör. biten bir dersin kaynaktan silinmesi) sayfada
        # gösterilmez; bu yüzden "son değişiklik" saatini de değiştirmemeli.
        new_ch = [c for c in diff(prev, data, now) if c["d"] >= today]
        changes = new_ch + changes
        built = now.strftime("%Y-%m-%d %H:%M") if new_ch else (prev.get("built") or now.strftime("%Y-%m-%d %H:%M"))
    else:
        new_ch = []
        built = prev.get("built") if prev else now.strftime("%Y-%m-%d %H:%M")
    # keep 21 days of history, drop changes for dates already past
    cutoff = (now - dt.timedelta(days=21)).strftime("%Y-%m-%d")
    changes = [c for c in changes if c["at"][:10] >= cutoff and c["d"] >= today][:300]
    # Student lookup table: numbers are stored only as salted PBKDF2 hashes, so the published file
    # does not list student numbers. The page derives the same hash from the number the student types.
    kdf = (prev or {}).get("kdf") or {"salt": os.urandom(16).hex(), "iter": 200000}
    salt = bytes.fromhex(kdf["salt"])
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from hashpool import hash_many
    HM = hash_many(set(st) | set(pm), salt, kdf["iter"])   # çekirdek başına bir süreç: aynı sonuç, daha hızlı
    H = HM.__getitem__
    sk = {}
    for no in sorted(set(st) | set(pm)):
        s_ = st.get(no)
        p_ = pm.get(no)
        h = H(no)
        if p_ is None and prev_sk.get(h):
            p_ = prev_sk[h][2]  # PDÖ subgroup comes from an uploaded list that is not re-downloaded
        sk[h] = [s_[0], s_[1], p_] if s_ else [p_[0], None, p_, 1]
    # students known only from the PDÖ list (not in the main list) are carried over as they were
    for h, rec in prev_sk.items():
        if h not in sk and len(rec) > 3:
            sk[h] = rec
    pub = {k: v for k, v in data.items() if k not in ("students", "pdo")}
    pub.update({"kdf": kdf, "sk": sk})
    data = pub
    data.update({"hash": content_hash, "built": built, "lastCheck": now.strftime("%Y-%m-%d %H:%M"),
                 "schedule": "saatte bir (günde 24 kez)", "changes": changes})
    json.dump(data, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(json.dumps({"changed": bool(prev) and prev.get("hash") != content_hash, "new_changes": len(new_ch),
                      "students": len(st), "events": len(ev), "uyg": len(uy), "amfi": len(am), "amfiWeek": week,
                      "pdo": len(pm), "secmeli": len(sec or []), "uyari": len(WARN)}, ensure_ascii=False))
    for w in WARN:
        print("uyarı:", w, file=sys.stderr)


if __name__ == "__main__":
    main()
