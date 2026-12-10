"""Dönem 6 (intörnlük): rotasyon tablosundan her alt grubun stajları (ad, başlangıç, bitiş, yer).

Rotasyon tablosu ('ROTASYON TABLOSU' sayfası) üç bloktan oluşur (A, B, C). Her blokta: grup satırı (A1, A2),
alt grup satırı ('HAFTA', A1-1, A1-2 …), 'BAŞLAMA/BİTİŞ' satırında A/B sütunları (dörtlü grup: A1-1A …),
sonra her hafta bir satır: hafta no · başlama · bitiş · 8 dörtlü grubun o haftaki stajı (birleşik hücreler).
Blok altındaki tek hücrelik satır (ör. "İNTÖRNLERE FİLMLER 14-15 EYLÜL 2026 (AZİZ SANCAR AMFİSİ)") duyuru olarak alınır.

Öğrenci listesi: 2'li grup (A2-1) · 4'lü grup (A2-1A) · sıra · numara · ad. Numara yayınlanan dosyaya yazılmaz.
Dönem 6'da sınav yok; staj notunu staj sorumlusu verir (sayfada not girişi gösterilmez).
"""
import datetime as dt
import re

from .common import clean, up, norm_no, tr_title, KaynakHatasi

SUB = re.compile(r"[A-H][1-9]-[1-9][AB]")
TR_AY = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]


def _d(v):
    """Excel tarihi -> date. Dönem 6 Temmuz'da başladığı için yıl kaynakta yazdığı gibi alınır."""
    if isinstance(v, dt.datetime):
        return v.date()
    if isinstance(v, dt.date):
        return v
    return None


def staj_adi(raw):
    """'HEKİMLİĞE DOĞRU VE HEKİMLİĞE MERHABA (AZİZ SANCAR AMFİSİ)' -> ('Hekimliğe Doğru ve Hekimliğe Merhaba', 'Aziz Sancar Amfisi')
    'KIRSAL HEK. (Teorik ders)' -> ('Kırsal Hekimlik (teorik ders)', '') · yer yalnız parantezde salon/amfi yazıyorsa."""
    t = clean(raw)
    yer = ""
    m = re.search(r"\(([^)]*)\)\s*$", t)
    if m and re.search(r"AMFİ|SALON|DERSLİK|HASTANE|KAMPÜS|BİNA", up(m.group(1))):
        yer = tr_title(m.group(1))
        t = t[:m.start()].strip()
    t = re.sub(r"\bHEK\.", "HEKİMLİK", t)
    ek = ""
    m = re.search(r"\(([^)]*)\)\s*$", t)
    if m:
        ek = " (" + clean(m.group(1)).lower().replace("i̇", "i") + ")"
        t = t[:m.start()].strip()
    return tr_title(t) + ek, yer


def rotations(sheets, warn, beklenen=8):
    grid = None
    for name, g in sheets.items():
        if "ROTASYON" in up(name):
            grid = g
    if grid is None:
        grid = next(iter(sheets.values()))
    rows, cols, duyuru = {}, None, []
    weeks = {}
    for i, r in enumerate(grid):
        a = clean(r[0]) if r and r[0] is not None else ""
        if up(a) == "HAFTA":
            cols = {}
            ab_row = grid[i + 1] if i + 1 < len(grid) else []
            for j in range(3, len(r)):
                base = clean(r[j]) if r[j] is not None else ""
                ab = clean(ab_row[j]) if j < len(ab_row) and ab_row[j] is not None else ""
                if re.fullmatch(r"[A-H][1-9]-[1-9]", base) and ab in ("A", "B"):
                    cols[j] = base + ab
            if len(cols) != beklenen:
                warn.append(f"satır {i + 1}: {len(cols)} dörtlü grup sütunu okundu ({beklenen} bekleniyordu)")
            continue
        if cols and re.fullmatch(r"\d+(\.0)?", a):
            w, b, e = int(float(a)), _d(r[1]), _d(r[2])
            if not b or not e:
                warn.append(f"satır {i + 1}: hafta {w} tarihleri okunamadı")
                continue
            if (e - b).days != 6 or b.weekday() != 0:
                raise KaynakHatasi("rot", f"hafta {w}: {b}–{e} Pazartesi–Pazar değil")
            if weeks.setdefault(w, (b, e)) != (b, e):
                raise KaynakHatasi("rot", f"hafta {w}: bloklarda farklı tarihler ({weeks[w]} / {(b, e)})")
            for j, sub in cols.items():
                v = clean(r[j]) if j < len(r) and r[j] is not None else ""
                rows.setdefault(sub, []).append((w, b, e, v))
            continue
        vals = {clean(x) for x in r if x is not None and clean(x)}
        if cols and len(vals) == 1:
            t = vals.pop()
            if not re.fullmatch(r"[A-H]\d?", t) and t not in duyuru:
                duyuru.append(t)
    return rows, weeks, duyuru


def staj_list(ws, adlandir=None, tatil=r"TATİL"):
    """haftalık satırlar -> ardışık aynı staj birleştirilmiş liste (adlandir/tatil: İngilizce Tıp için, bkz. e6.py)"""
    out = []
    for w, b, e, v in sorted(ws):
        if out and out[-1]["raw"] == v and (b - dt.date.fromisoformat(out[-1]["e"])).days == 1:
            out[-1]["e"] = e.isoformat()
            out[-1]["h"] += 1
            continue
        out.append({"raw": v, "b": b.isoformat(), "e": e.isoformat(), "h": 1})
    res = []
    for x in out:
        if not x["raw"]:
            continue
        ad, yer = (adlandir or staj_adi)(x["raw"])
        it = {"ad": ad, "b": x["b"], "e": x["e"], "h": x["h"]}
        if yer:
            it["y"] = yer
        U = up(x["raw"])
        if re.search(tatil, U):
            it["k"] = "tatil"
        res.append(it)
    return res


def duyuru_item(t):
    """'İNTÖRNLERE FİLMLER 14-15 EYLÜL 2026 (AZİZ SANCAR AMFİSİ)' -> {t, d, d2, y}"""
    ad, yer = staj_adi(t)
    it = {"t": ad}
    if yer:
        it["y"] = yer
    m = re.search(r"(\d{1,2})\s*(?:-\s*(\d{1,2}))?\s+([A-Za-zÇĞİÖŞÜçğıöşü]+)\s+(\d{4})", t)
    if m:
        ay = next((k + 1 for k, n in enumerate(TR_AY) if up(n)[:3] == up(m.group(3))[:3]), None)
        if ay:
            it["d"] = dt.date(int(m.group(4)), ay, int(m.group(1))).isoformat()
            if m.group(2):
                it["d2"] = dt.date(int(m.group(4)), ay, int(m.group(2))).isoformat()
            it["t"] = clean(re.sub(r"\d{1,2}\s*(-\s*\d{1,2})?\s+[A-Za-zÇĞİÖŞÜçğıöşü]+\s+\d{4}", "", ad))
    return it


def students(sheets, warn):
    out = {}
    for grid in sheets.values():
        for r in grid:
            if len(r) < 5:
                continue
            no = norm_no(r[4])
            g4 = up(clean(r[2])).replace(" ", "") if r[2] is not None else ""
            if not no or not SUB.fullmatch(g4):
                continue
            g2 = up(clean(r[1])).replace(" ", "") if r[1] is not None else ""
            if g2 and g2 != g4[:-1]:
                warn.append(f"listede 2'li grup '{g2}' ile 4'lü grup '{g4}' uyuşmuyor; 4'lü grup esas alındı")
            if no in out and out[no][-1] != g4:
                raise KaynakHatasi("ogrenci", f"bir numara iki farklı gruba yazılmış ({out[no][-1]} / {g4})")
            out[no] = [g4[:2], g4[:-1], g4]
    return out


def build(src):
    warn = []
    rows, weeks, duyuru = rotations(src["rot"], warn)
    rot = {sub: staj_list(ws) for sub, ws in sorted(rows.items())}
    st = students(src["ogrenci"], warn)
    nweeks = len(weeks)
    for sub, ws in rows.items():
        bos = [w for w, b, e, v in ws if not v]
        if bos:
            warn.append(f"{sub}: {len(bos)} haftada staj yazılmamış (hafta {', '.join(map(str, bos[:6]))})")
        if len(ws) != nweeks:
            raise KaynakHatasi("rot", f"{sub}: {len(ws)} hafta (tabloda {nweeks})")
    eksik = sorted({t[-1] for t in st.values()} - set(rot))
    if eksik:
        raise KaynakHatasi("rot", "öğrenci listesindeki gruplar rotasyon tablosunda yok: " + ", ".join(eksik))
    wk = sorted(weeks.values())
    data = {"v": 1, "donem": 6, "events": [], "uyg": [], "amfi": [], "rot": rot,
            "duyuru": [duyuru_item(t) for t in duyuru],
            "yil": {"b": wk[0][0].isoformat(), "e": wk[-1][1].isoformat()} if wk else None}
    stats = {"students": len(st), "groups": len(rot), "weeks": nweeks,
             "staj": sum(len(v) for v in rot.values()), "kullanilan": len({t[-1] for t in st.values()})}
    need = {"students": 200, "groups": 8, "weeks": 40, "kullanilan": 8}
    return data, st, stats, need, warn
