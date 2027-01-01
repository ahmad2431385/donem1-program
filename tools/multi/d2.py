"""Dönem 2 Türkçe: öğrenci listesi (grup A–H, alt grup a1/a2), ders programı, uygulama tablosu, amfi."""
import datetime as dt
import json
import os
import re
from .common import cell, clean, low, up, tr_title, parse_date, time_range, norm_no, ders_rows, amfi_rows

GROUPS = list("ABCDEFGH")


def students(grid):
    out = {}
    for r in grid:
        no = norm_no(cell(r, 2))
        g = up(cell(r, 0))
        if no and g in GROUPS:
            a = low(cell(r, 1))
            out[no] = [g] + ([a] if re.fullmatch(r"[a-h][12]", a) else [])
    return out


def _groups_in(v):
    """'A' · 'AB' · 'ABCD 2/1' · 'A-B Grubu' · 'EFGH 1/2' -> ['A','B',...]"""
    toks = re.split(r"[\s,+\-/]+", up(re.sub(r"\(.*?\)", " ", v)))
    out = []
    for t in toks:
        if re.fullmatch(r"[A-H]{1,8}", t):
            out += list(t)
    return sorted(set(out))


def _name(n):
    n = clean(re.sub(r"\(\s*\d+\s*\)", "", n))
    n = re.sub(r"\s+\d+$", "", n)
    if re.search(r"(?i)sınav", n):
        n = re.sub(r"(?i)\s*sınav.*$", "", n) + " Uygulama Sınavı"
    return n


def _place(p):
    p = clean(p)
    if not p or "web sitesinde" in low(p) or low(p) == "uygulama":
        return ""
    if up(p) == "AMFİ":
        return "Amfi programına bak"
    return p


def uygulama(grid, gruplar=GROUPS, grup_oku=_groups_in, baslik=tr_title):
    """varsayılanlar Türkçe Dönem 2 (grup A–H); İngilizce Tıp kendi grup okuyucusu ve başlık biçimiyle çağırır"""
    out, warn = [], []
    dilim, sess, in_block = "", None, False
    for i, r in enumerate(grid):
        vals = [cell(r, j) for j in range(len(r))]
        nonempty = [v for v in vals if v]
        if not nonempty:
            in_block = False
            continue
        a = vals[0]
        if len(nonempty) >= 3 and len(set(nonempty)) == 1 and not low(a).startswith("dönem 2 dikey"):
            dilim = baslik(re.sub(r"\s*-\s*(\d)$", r" \1", clean(a)))
            in_block = False
            continue
        if low(a).startswith("uygulama adı"):
            sess = {}
            for j in range(2, len(vals)):
                d = parse_date(vals[j])
                s, e = time_range(vals[j])
                if d:
                    sess[j] = (d.isoformat(), s, e)
            in_block = bool(sess) or low(vals[1] if len(vals) > 1 else "").startswith("uygulama yeri")
            continue
        if not in_block or not a or a.endswith(":") or not any(vals[2:]):
            if a.endswith(":") or (a and not any(vals[2:])):
                in_block = False
            continue
        name, place = _name(a), _place(vals[1] if len(vals) > 1 else "")
        if low(name).startswith("anatomi"):
            continue  # anatomi tarihleri ders programında tüm sınıfa ayrıca yer alıyor
        star_cols = []
        for j in range(2, len(vals)):
            v = vals[j]
            if not v or v in ("-", "–") or re.fullmatch(r"[\d.:\s\-–]+", v):
                continue
            d, s, e = sess.get(j, (None, None, None))
            if not d or "TÜM" in up(v):
                dd = parse_date(v)
                ts, te = time_range(v)
                if dd:
                    d, s, e = dd.isoformat(), ts or s, te or e
            if not d:
                warn.append(f"uyg satır {i+1}: '{name}' sütun {j+1} tarihsiz: {v[:30]}")
                continue
            if v.strip() == "*":
                star_cols.append((j, d, s, e))
                continue
            g = ["*"] if "TÜM" in up(v) else grup_oku(v)
            if not g:
                warn.append(f"uyg satır {i+1}: '{name}' sütun {j+1} grup okunamadı: {v[:30]}")
                continue
            out.append({"d": d, "s": s, "e": e, "n": name, "hoca": "", "g": g, "y": place, "dl": dilim, "_c": (i, j)})
        for j, d, s, e in star_cols:
            # "her": tabloda '*' (o saatte başka uygulamaya yazılmamış herkes); PDÖ oturumu olan öğrencide gösterilmez
            out.append({"d": d, "s": s, "e": e, "n": name, "hoca": "", "g": ["*rest"], "y": place, "dl": dilim, "_c": (i, j), "her": 1})
    # '*' = o oturumda başka uygulamaya yazılmamış gruplar
    taken = {}
    for u in out:
        if u["g"] != ["*rest"]:
            for g in (gruplar if u["g"] == ["*"] else u["g"]):
                taken.setdefault((u["d"], u["s"]), set()).add(g)
    for u in out:
        if u["g"] == ["*rest"]:
            rest = [g for g in gruplar if g not in taken.get((u["d"], u["s"]), set())]
            u["g"] = rest if len(rest) < len(gruplar) else ["*"]
        u.pop("_c", None)
    seen, uniq = set(), []
    for u in out:
        k = (u["d"], u["s"], u["n"], tuple(u["g"]))
        if k not in seen:
            seen.add(k)
            uniq.append(u)
    return uniq, warn


# ---------------- Dikey Koridor II uygulama takvimi (konu, hoca, yer ve grup) ----------------
AYLAR = {"ocak": 1, "şubat": 2, "mart": 3, "nisan": 4, "mayıs": 5, "haziran": 6, "temmuz": 7, "ağustos": 8,
         "eylül": 9, "eylü": 9, "ekim": 10, "kasım": 11, "aralık": 12}
GUNLER = ["pazartesi", "salı", "çarşamba", "perşembe", "cuma", "cumartesi", "pazar"]
GENEL_DK = ("Beceri", "Dikey Koridor II")   # uygulama tablosunda konu yazılmadan geçen Dikey Koridor oturumları


def dikey(grid):
    """Satır: oturum ('1/1\\n7 Eylül 2026 Pazartesi\\n08:30-10:20'); sütun: konu ('Onam Alma\\nProf. Dr. …\\nYeri');
    hücre: grup(lar) ('E', 'AB') ya da 'Telafi (Tüm Gruplar)'. Yıl, akademik yıla göre düzeltilir (Eylül–Aralık 2026, Ocak–Haziran 2027)."""
    warn, out = [], []
    if not grid:
        return out, warn
    heads = {}
    for j, v in enumerate(grid[0]):
        if j and v and clean(str(v)):
            parts = [clean(x) for x in str(v).split("\n") if clean(x)]
            heads[j] = parts
    for i, r in enumerate(grid[1:], 2):
        a = str(r[0]) if r and r[0] else ""
        if not a:
            continue
        t = low(a)
        m = re.search(r"(\d{1,2})\s+([a-zçğıöşü]+)\s+\d{4,5}", t)
        tm = re.search(r"(\d{1,2})[:.](\d{2})\s*-\s*(\d{1,2})[:.](\d{2})", t)
        vals = {j: clean(str(r[j])) for j in heads if j < len(r) and r[j] not in (None, "") and clean(str(r[j]))}
        vals = {j: v for j, v in vals.items() if v != clean(a)}   # birleşik satır ('TÜM GRUPLAR …') konu belirtmiyor
        if not vals:
            if "tüm gruplar" in t:
                warn.append(f"dikey satır {i}: tüm gruplar oturumu, konu yazılmamış; atlandı")
            continue
        mon = AYLAR.get(m.group(2)) if m else None
        if not (m and mon and tm):
            warn.append(f"dikey satır {i}: tarih/saat okunamadı: {a[:40]!r}")
            continue
        d = dt.date(2026 if mon >= 9 else 2027, mon, int(m.group(1)))
        gun = next((g for g in GUNLER if g in t), None)
        if gun and GUNLER[d.weekday()] != gun:
            warn.append(f"dikey satır {i}: {d} {GUNLER[d.weekday()]}, belgede '{gun}' yazıyor (tarih esas alındı)")
        s, e = f"{int(tm.group(1)):02d}:{tm.group(2)}", f"{int(tm.group(3)):02d}:{tm.group(4)}"
        for j, v in vals.items():
            h = heads[j]
            g = ["*"] if "TELAF" in up(v) or "TÜM" in up(v) else sorted(set(c for c in up(v).replace(" ", "") if c in GROUPS))
            if not g:
                warn.append(f"dikey satır {i}: grup okunamadı: {v[:30]!r}")
                continue
            out.append({"d": d.isoformat(), "s": s, "e": e, "konu": h[0], "hoca": h[1] if len(h) > 1 else "",
                        "y": _dk_yer(h[2]) if len(h) > 2 else "", "g": g, "telafi": "TELAF" in up(v)})
    return out, warn


def _dk_yer(p):
    return "Amfi programına bak" if "AMFİ PROGRAM" in up(p) else _place(p)


def dikey_enrich(uy, atamalar, warn):
    """Uygulama tablosundaki konusuz Dikey Koridor oturumunu, o gruba atanmış konuyla (hoca ve yeriyle) değiştirir."""
    for a in atamalar:
        ayni = [u for u in uy if u["d"] == a["d"] and u["s"] == a["s"]]
        dl = next((u.get("dl", "") for u in ayni if u.get("dl")), "")
        if a["telafi"]:
            # tabloda bu saatte konusuz yazılan Dikey Koridor oturumu bu telafinin kendisidir: iki kez gösterilmez
            for u in ayni:
                if u["n"] in GENEL_DK and u["e"] == a["e"]:
                    u["g"] = []
            uy.append({"d": a["d"], "s": a["s"], "e": a["e"], "n": f"Dikey Koridor II · {a['konu']} (telafi)", "hoca": a["hoca"],
                       "g": ["*"], "y": a["y"], "dl": dl})
            continue
        for g in a["g"]:
            gen = next((u for u in ayni if u["n"] in GENEL_DK and (g in u["g"] or u["g"] == ["*"])), None)
            if gen:
                gen["g"] = [x for x in (GROUPS if gen["g"] == ["*"] else gen["g"]) if x != g]
                dl = gen.get("dl") or dl
            elif any(g in u["g"] or u["g"] == ["*"] for u in ayni):
                warn.append(f"dikey {a['d']} {a['s']} {g}: tabloda bu saatte grubun başka uygulaması var ({a['konu']} yine eklendi)")
        uy.append({"d": a["d"], "s": a["s"], "e": a["e"], "n": f"Dikey Koridor II · {a['konu']}", "hoca": a["hoca"],
                   "g": a["g"], "y": a["y"], "dl": dl})
    return [u for u in uy if u["g"]]


# ---------------- Anatomi uygulaması: grup (1–3) saatleri, öğrencinin salonu ve masası ----------------
ANATOMI = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static", "d2_anatomi.json")


def anatomi_static():
    try:
        return json.load(open(ANATOMI, encoding="utf-8"))
    except (OSError, ValueError):
        return None


def anatomi_events(ev, prog, warn):
    """Programdaki 'DİSEKSİYON' satırları (aynı gün, aynı saat) yalnız o saatin anatomi grubuna gösterilir.
    'an:?' = salon listesinde olmayan öğrenciler: üç saati de görmeye devam eder."""
    for p in prog:
        hit = [e for e in ev if e["d"] == p["d"] and e["s"] == p["s"] and ("DİSEK" in up(e["t"]) or "ANATOM" in up(e.get("y", "")))]
        if not hit:
            warn.append(f"anatomi {p['d']} {p['s']}: programda diseksiyon satırı yok")
        for e in hit:
            e["g"] = [f"an:{p['grup']}", "an:?"]
            e["an"] = 1


def anatomi_tags(h, ogr):
    """Öğrencinin (karma) anatomi etiketleri: ['an:2', 'anyer:1.3'] ya da listede yoksa ['an:?']."""
    v = (ogr or {}).get(h)
    if not v:
        return ["an:?"]
    g, s, m = v.split(".")
    return [f"an:{g}", f"anyer:{s}.{m}"]


# ---------------- PDÖ grup listesi (ör. "2026-2027 D2 TR Metabolizma PDÖ") ----------------
# Düzen: başlık satırı (Grup Adı · Öğrenci No · Ad · Soyad · iki oturumun tarihi ve saati: "3 Aralık 2026 Perşembe
# 8.30-10.20"), altında o PDÖ grubunun öğrencileri (a1 … h4); her hücrede eğitici ve salon. Gruplar bloklar hâlinde,
# her blok kendi tarihleriyle. Salon "ilk oturum X … ikinci oturum ?" diye oturum oturum yazılabilir; "?" = belli değil.
UNVAN = re.compile(r"(Prof\.|Doç\.|Dr\.|Uzm\.|Uzman|Öğr\.|Arş\.|Gör\.)", re.I)


def _pdo_hucre(v, sira):
    """hücre -> (eğitici, salon); sira: 0 = ilk oturum, 1 = ikinci oturum"""
    lines = [clean(x) for x in str(v or "").split("\n") if clean(x)]
    hoca = next((x for x in lines if UNVAN.search(x)), "")
    rest = []
    for x in lines:
        if x == hoca:
            continue
        # '1. Oturum: Hulusi Behçet Kütüphanesi' satırının altına yazılan 'Salon 3' o oturumun salonunun devamıdır
        if rest and re.match(r"(?i)^salon\s*\d+$", x) and re.match(r"(?i)^(ilk|birinci|ikinci|[12]\.?)\s*oturum", rest[-1]):
            rest[-1] += " " + x
        else:
            rest.append(x)
    salon = ""
    ot = [re.match(r"(?i)^(ilk|birinci|1\.?)\s*oturum\s*:?\s*(.*)$", x) or re.match(r"(?i)^(ikinci|2\.?)\s*oturum\s*:?\s*(.*)$", x) for x in rest]
    if any(ot):
        for x, m in zip(rest, ot):
            if m and (sira == 0) == bool(re.match(r"(?i)ilk|birinci|1", m.group(1))):
                salon = m.group(2).strip()
    else:
        salon = " ".join(rest)
    if salon.strip(" ?") == "":
        salon = ""
    return hoca, salon


def pdo_listesi(grid, warn):
    """-> ({grup: {"ses": [{d, s, e, hoca, y, not?}]}}, {numara: [grup, …]})
    Bir numara iki gruba yazılmışsa ikisi de tutulur (hangisi doğru, tahmin edilmez; öğrenciye not gösterilir)."""
    num = re.compile(r"^\d{9,11}(\.0)?$")
    gruplar, ogr, cols = {}, {}, None
    for i, r in enumerate(grid):
        if cell(r, 2) == "Öğrenci No":
            cols = []
            for j in range(5, len(r)):
                v = cell(r, j)
                d = parse_date(v) if v else None
                s, e = time_range(v) if v else (None, None)
                if d and s and e:
                    cols.append((j, d.isoformat(), s, e))
            if not cols:
                warn.append(f"PDÖ satır {i + 1}: başlıkta tarih/saat okunamadı")
            continue
        no = norm_no(cell(r, 2)) if num.match(cell(r, 2)) else ""
        grp = low(cell(r, 1))
        if not no or not cols:
            continue
        if not re.fullmatch(r"[a-h][1-9]", grp):
            warn.append(f"PDÖ satır {i + 1}: grup adı okunamadı ({grp[:10]})")
            continue
        if no in ogr and grp not in ogr[no]:
            warn.append(f"PDÖ: bir numara iki gruba yazılmış ({', '.join(ogr[no])} / {grp}); ikisi de gösterilir")
        if grp not in ogr.setdefault(no, []):
            ogr[no].append(grp)
        G = gruplar.setdefault(grp, {"ses": {}})
        for sira, (j, d, s, e) in enumerate(cols):
            hoca, y = _pdo_hucre(r[j] if j < len(r) else None, sira)
            k = (d, s, e)
            if k not in G["ses"]:
                G["ses"][k] = {"d": d, "s": s, "e": e, "hoca": hoca, "y": y}
            elif (G["ses"][k]["hoca"], G["ses"][k]["y"]) != (hoca, y):
                warn.append(f"PDÖ {grp} {d}: grubun öğrencilerinde farklı eğitici/salon yazılmış; ilki alındı")
    for grp, G in gruplar.items():
        G["ses"] = sorted(G["ses"].values(), key=lambda x: (x["d"], x["s"]))
    # aynı gün diğer gruplardan farklı saat yazılmışsa (ör. 10.20 yerine 10.00) kaynaktaki saat gösterilir, not düşülür
    from collections import Counter
    cnt = Counter((x["d"], x["s"], x["e"]) for G in gruplar.values() for x in G["ses"])
    for grp, G in gruplar.items():
        for x in G["ses"]:
            ayni = [(k, n) for k, n in cnt.items() if k[0] == x["d"] and k != (x["d"], x["s"], x["e"])]
            if ayni and max(n for _, n in ayni) > cnt[(x["d"], x["s"], x["e"])]:
                k = max(ayni, key=lambda t: t[1])[0]
                x["not"] = f"PDÖ listesinde bu grubun saati {x['s']}–{x['e']} yazılmış; diğer gruplarda {k[1]}–{k[2]}."
                warn.append(f"PDÖ {grp} {x['d']}: saat {x['s']}–{x['e']} (diğer gruplarda {k[1]}–{k[2]})")
    return gruplar, ogr


def pdo_bagla(ev, am, gruplar):
    """Ders programında ("PDÖ- F2 Grubu") ve amfi programında ("DÖNEM 2 F 4 GRUBU PDÖ") tek bir PDÖ grubuna yazılmış
    satırlar yalnız o PDÖ grubuna (etiket 'pdo:f2') ait olur; uygulama alt gruplarıyla (a1, a2 …) karışmaz."""
    rx = re.compile(r"(?<![A-ZÇĞİÖŞÜ])([A-H])\s*-?\s*([1-9])\s*GRUBU")
    for e in ev:
        U = up(e["t"])
        m = "PDÖ" in U and rx.search(U)
        if m and f"{m.group(1).lower()}{m.group(2)}" in gruplar:
            e["g"] = [f"pdo:{m.group(1).lower()}{m.group(2)}"]
            e["k"] = "pdo"
    for a in am:
        U = up(a["t"])
        m = "PDÖ" in U and rx.search(U)
        if m and f"{m.group(1).lower()}{m.group(2)}" in gruplar:
            a["g"] = [f"pdo:{m.group(1).lower()}{m.group(2)}"]
            a["pdo"] = 1


YALNIZ_PDO = ("Dönem 2 öğrenci listesinde numaran yok; yalnız PDÖ listesinde varsın. Program, PDÖ grubunun harfine göre gösteriliyor; "
              "ders ve uygulama grubun bundan farklı olabilir. Alt grup uygulamaları gösterilmiyor. Hangi derslere ve uygulamalara "
              "katılacağını dönem koordinatörlüğünden teyit et.")


def yalniz_pdo_ekle(data, st, pdo_disi, kayitli):
    """PDÖ listesinde olup hiçbir dönemin öğrenci listesinde olmayan numara (yoksa siteye hiç giremezdi): Dönem 2'ye PDÖ
    grubunun harfiyle eklenir ('kismi': hesabında teyit notu). kayitli(no): numara başka bir dönemde kayıtlı mı? -> eklenen sayısı"""
    yeni = {no: [g for g, _ in gs] for no, gs in (pdo_disi or {}).items() if gs and no not in st and not kayitli(no)}
    for no, gs in yeni.items():
        st[no] = [gs[0][0].upper()] + [f"pdo:{g}" for g in gs] + ["kismi"]
    if yeni:
        data["teyit"] = (data.get("teyit") or []) + [{"g": ["kismi"], "t": YALNIZ_PDO}]
    return len(yeni)


def build(src):
    """src: {'ogrenci': ızgara, 'ders': ızgara, 'uyg': ızgara, 'amfi': ızgara, 'pdo': {sayfa: ızgara} | None}"""
    st = students(src["ogrenci"])
    ev = ders_rows(src["ders"])
    uy, warn = uygulama(src["uyg"])
    dk = src.get("dikey")
    if dk:
        sheet = dk.get("TR") or next(iter(dk.values()))
        atamalar, w = dikey(sheet)
        warn += w
        uy = dikey_enrich(uy, atamalar, warn)
    an = anatomi_static()
    if an:
        anatomi_events(ev, an["program"], warn)
    week, am = amfi_rows(src["amfi"], 2, warn=warn)
    data = {"v": 1, "donem": 2, "amfiWeek": week, "events": ev, "uyg": uy, "amfi": am,
            "groups": {"g": GROUPS}}
    # PDÖ grup listesi: öğrenciye 'pdo:a1' etiketi, gruplara oturumlar (eğitici, salon). Okunamazsa ya da öğrencilerin
    # çoğu eşleşmezse kullanılmaz: derleyici (build_all) önceki PDÖ verisini korur ve bildirir.
    pdo = src.get("pdo")
    n_pdo = 0
    if pdo:
        try:
            gruplar, ogr = pdo_listesi(next(iter(pdo.values())), warn)
            eslesen = {no: g for no, g in ogr.items() if no in st}
            if len(eslesen) < 200 or len(gruplar) < 8:
                raise ValueError(f"PDÖ listesinden {len(eslesen)} öğrenci ve {len(gruplar)} grup okundu (en az 200 öğrenci, 8 grup beklenir)")
            dl = {}
            for e in ev:   # oturumun dilimi: o günün ders programındaki dilim
                if e.get("dl"):
                    dl.setdefault(e["d"], {}).setdefault(e["dl"], 0)
                    dl[e["d"]][e["dl"]] += 1
            for G in gruplar.values():
                for x in G["ses"]:
                    if dl.get(x["d"]):
                        x["dl"] = max(dl[x["d"]], key=dl[x["d"]].get)
            for no, gs in eslesen.items():
                st[no] = st[no] + [f"pdo:{g}" for g in gs]
            data["pdoGroups"] = gruplar
            pdo_bagla(ev, am, gruplar)
            n_pdo = len(eslesen)
            # PDÖ listesinde olup Dönem 2 öğrenci listesinde olmayan numaralar (ör. Dönem 2 PDÖ'sünü tekrar alan üst dönem
            # öğrencisi): build_all, öğrencinin kayıtlı olduğu Türkçe dönemde teyit notu gösterir (İngilizce Tıp'taki gibi).
            # Geçici alandır; build_all hemen siler, numara hiçbir dosyaya yazılmaz.
            data["_pdo_disi"] = {no: [(g, [(x["d"], x["s"], x["e"]) for x in gruplar[g]["ses"]]) for g in gs if g in gruplar]
                                 for no, gs in ogr.items() if no not in st}
            if len(ogr) > len(eslesen):
                warn.append(f"PDÖ listesindeki {len(ogr) - len(eslesen)} numara Dönem 2 öğrenci listesinde yok")
        except Exception as ex:  # noqa: BLE001
            data["_pdo_hata"] = str(ex)[:200]
            warn.append("PDÖ listesi kullanılamadı: " + str(ex)[:160])
    stats = {"students": len(st), "events": len(ev), "uyg": len(uy), "amfi": len(am), "pdo": n_pdo}
    need = {"students": 300, "events": 900, "uyg": 100}
    return data, st, stats, need, warn
