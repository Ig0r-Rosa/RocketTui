#!/usr/bin/env python3
"""Download popular Steam game covers and convert to RocketTui pixel-art icons.

- Picks 500 popular games from Steam app list + SteamSpy (no key) ranking.
- Downloads logo-less capsule images (library_600x900.jpg preferred).
- Converts to 28x16 PNG pixel art icons used by the launcher.
"""

from __future__ import annotations

import json
import math
import random
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "tuilauncher_app" / "assets" / "covers"
MANIFEST = ASSETS / "manifest.json"
W, H = 28, 16
TARGET = 500


def fetch_json(url: str, timeout: int = 30):
    req = urllib.request.Request(url, headers={"User-Agent": "rockettui-icon-builder/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def fetch_bytes(url: str, timeout: int = 30) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "rockettui-icon-builder/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


CURATED_IDS = json.loads(Path("/tmp/opencode/popular_ids.json").read_text()) if Path("/tmp/opencode/popular_ids.json").exists() else []


def popular_games() -> list[dict]:
    """Return candidate popular games (Steam appids)."""
    games = []
    seen = set()

    # Steam official most played (good signal).
    try:
        data = fetch_json("https://api.steampowered.com/ISteamChartsService/GetMostPlayedGames/v1/?count=200")
        for item in data.get("response", {}).get("ranks", []):
            aid = int(item.get("appid", 0))
            if aid and aid not in seen:
                seen.add(aid)
                games.append({"appid": aid, "name": str(aid), "score": 100000 - int(item.get("rank", 999))})
    except Exception as e:
        print("steam charts failed:", e, file=sys.stderr)

    # SteamSpy popular lists.
    endpoints = [
        ("top100in2weeks", [str(i) for i in range(0, 10)]),
        ("top100forever", [str(i) for i in range(0, 10)]),
        ("top100owned", [str(i) for i in range(0, 10)]),
    ]
    for req, pages in endpoints:
        for page in pages:
            try:
                url = f"https://steamspy.com/api.php?request={req}&page={page}"
                data = fetch_json(url, timeout=30)
                if not isinstance(data, dict):
                    continue
                for appid, info in data.items():
                    try:
                        aid = int(appid)
                    except ValueError:
                        continue
                    if aid in seen or not isinstance(info, dict):
                        continue
                    seen.add(aid)
                    ccu = info.get("ccu") or 0
                    try:
                        score = int(ccu)
                    except Exception:
                        score = 0
                    games.append({"appid": aid, "name": info.get("name", str(aid)), "score": score})
            except Exception as e:
                print("steamspy failed:", req, page, e, file=sys.stderr)
            time.sleep(0.15)

    # Curated fallback list (big, stable).
    for aid in CURATED_IDS:
        aid = int(aid)
        if aid in seen:
            continue
        seen.add(aid)
        games.append({"appid": aid, "name": str(aid), "score": 0})

    # Fill/supplement from Steam app list by known-popular anchors.
    anchors = [
        730,570,440,1172470,271590,578080,252490,1091500,1245620,292030,413150,367520,105600,
        504230,1794680,2379780,239030,1145360,945360,322330,1086940,381210,550,620,400,220,70,
        72850,377160,227300,8930,289070,812140,427520,582010,1085660,1551360,1938090,2358720,
        218620,304930,646570,739630,553850,1097150,1449850,1240440,1174180,230410,359550,
        252950,236390,433850,698780,275850,582660,594570,814380,990080,1517290,1593500,1971870,
        1811260,2050650,1446780,1063730,1326470,1817070,1942280,2519060,261550,219990,2139460,
        108600,264710,444200,648800,1222670,1818750,1281930,346110,255710,230290,287700,250900,
        391540,548430,632360,960090,1139900,1426210,1677740,1693980,1888930,1928980,1966720,
        2001120,2054970,2138330,2162800,2246340,2252570,2321470,2357570,2379300,2507950,
        2694490,284160,311210,374320,431960,489830,578650,632470,739630,755790,813780,892970,
        960170,1057090,1142710,1203220,1238810,1284210,1325200,1332010,1424330,1466860,
        1506830,1569040,1623730,1659040,1716740,1774580,1817190,1904540,1943950,2051000,
        2108330,2184340,221100,222880,22380,227940,236850,238960,242760,244850,251570,
        262060,265930,268910,271590,275390,280790,284160,289650,294100,301520,305620,
        311690,322500,32470,333950,346940,35140,362890,374320,379720,386180,391220,393380,
        394360,4000,413150,418370,424840,42700,43110,435150,444090,457140,460930,477160,
        49520,504370,524220,526870,552520,578080,582010,594650,601150,611790,620980,632360,
        648800,677620,700330,728880,739630,750920,774361,782330,814380,823500,848450,863550,
        881100,8930,899770,920210,945360,960090,976730,990080,105600,1085660,1091500,1172470,
        1174180,1238840,1245620,1286830,1293830,1313140,1336490,1364780,1426210,1454400,
        1468810,1517290,1593500,1621690,1675200,1811260,1905180,1938090,1966720,2050650,
        2138710,2221490,2252570,2357570,2519060,2694490,275850,294100,322170,3241660,367520,
        383180,413150,431960,504230,548430,632360,730,753640,814380,892970,949230,990080,
        1086940,1144200,1172620,1203620,1245620,1289310,1337520,1449850,1527950,1657630,
        1778820,1938010,209000,2215430,2354600,2479810,2715900,2841600,2943650,306130,
        322330,346110,359550,377160,3932890,400750,418530,427520,435400,440,460950,480490,
        502500,518790,532210,548570,570940,582160,601510,620,632470,646270,671860,692850,
        703080,714010,730310,739100,742120,760060,780310,800280,814000,823130,835570,848370,
        863550,883710,900883,915810,933110,952060,976310,994280,1016920,1030840,1049410,
        1062090,107410,1092790,1118200,113200,1142710,1158310,1170950,1184370,1190460,
        1207590,1222140,1235140,1250410,1262350,1272080,1282100,1290000,1304930,1328670,
        1343400,1361210,1371580,1382330,1399780,1407200,1422450,1435790,1455840,1462040,
        1476970,1481400,1506510,1533390,1547000,1562430,1577120,1599600,1604030,1627720,
        1643320,1659420,1672970,1687950,1703340,1712830,1721470,1743850,1761390,1782210,
        1794960,1811990,1824220,1832640,1850570,1868140,1888160,1902490,1928420,1947070,
        1962660,1985960,1997040,2012840,2027500,2043600,2072450,2080690,2096610,2114200,
        2124490,2144740,2161700,2179850,2195250,2218750,2231450,2246340,2254740,2273000,
        2290180,230410,2315690,2334730,2358720,2379780,2399830,2420510,2442100,2461850,
        2488620,250900,252490,255710,261550,269950,275390,281990,287700,292030,294100,
        304050,311210,3240220,346110,359550,367520,374320,381210,391540,4000,413150,427520,
        431960,440900,489830,504230,526870,550,570,578080,582010,594570,620,632360,646570,
        730,739630,755790,813780,892970,945360,990080
    ]
    for aid in anchors:
        if aid in seen:
            continue
        seen.add(aid)
        games.append({"appid": aid, "name": str(aid), "score": 0})

    # Stable order by score desc then appid
    games.sort(key=lambda g: (-g["score"], g["appid"]))
    # unique by appid preserve order
    out = []
    seen2 = set()
    for g in games:
        if g["appid"] in seen2:
            continue
        seen2.add(g["appid"])
        out.append(g)
        if len(out) >= TARGET * 2:  # extra candidates for failed downloads
            break
    return out


def decode_image(data: bytes):
    # Try Pillow, else fallback to simple PNG/JPG via pillow-less? use PIL only.
    from PIL import Image
    import io
    img = Image.open(io.BytesIO(data))
    img.load()
    return img.convert("RGB")


def to_pixel_art(img, w=W, h=H, source_kind=""):
    from PIL import Image, ImageEnhance
    # Crop to reduce logo/text areas. Portrait library art often has logo in lower-middle.
    iw, ih = img.size
    if iw < ih:
        # portrait: keep upper portion, avoid bottom logo band
        img = img.crop((0, int(ih * 0.05), iw, int(ih * 0.78)))
    elif iw > ih * 1.5:
        # wide header/hero: center crop
        img = img.crop((int(iw * 0.15), int(ih * 0.1), int(iw * 0.85), int(ih * 0.9)))
    # Center-crop to target aspect then resize to tiny pixels.
    target_ratio = w / h
    iw, ih = img.size
    src_ratio = iw / ih
    if src_ratio > target_ratio:
        nw = int(ih * target_ratio)
        left = (iw - nw) // 2
        img = img.crop((left, 0, left + nw, ih))
    else:
        nh = int(iw / target_ratio)
        top = int((ih - nh) * 0.35)
        img = img.crop((0, top, iw, top + nh))
    img = img.resize((w, h), Image.LANCZOS)
    img = ImageEnhance.Contrast(img).enhance(1.3)
    img = ImageEnhance.Color(img).enhance(1.2)
    img = ImageEnhance.Sharpness(img).enhance(1.3)
    img = img.quantize(colors=24, method=Image.MEDIANCUT, dither=Image.Dither.NONE).convert("RGB")
    return img


def candidate_urls(appid: int) -> list[str]:
    base = f"https://cdn.cloudflare.steamstatic.com/steam/apps/{appid}"
    # Prefer art-heavy images; headers often contain big logos.
    return [
        f"{base}/library_600x900.jpg",
        f"{base}/library_600x900_2x.jpg",
        f"{base}/capsule_616x353.jpg",
        f"{base}/header.jpg",
    ]


def main() -> None:
    ASSETS.mkdir(parents=True, exist_ok=True)
    games = popular_games()
    print(f"candidates: {len(games)}")
    manifest = []
    used = 0
    for g in games:
        if used >= TARGET:
            break
        appid = g["appid"]
        out = ASSETS / f"{used:03d}-{appid}.png"
        if out.exists():
            manifest.append({"index": used, "appid": appid, "name": g.get("name", ""), "file": out.name})
            used += 1
            continue
        data = None
        for url in candidate_urls(appid):
            try:
                data = fetch_bytes(url, timeout=20)
                if len(data) < 1000:
                    data = None
                    continue
                break
            except Exception:
                data = None
        if not data:
            continue
        try:
            img = decode_image(data)
            art = to_pixel_art(img)
            art.save(out, format="PNG", optimize=True)
            manifest.append({"index": used, "appid": appid, "name": g.get("name", ""), "file": out.name})
            used += 1
            if used % 25 == 0:
                print(f"ok {used}/{TARGET}")
        except Exception as e:
            print("skip", appid, e, file=sys.stderr)
        time.sleep(0.05)

    MANIFEST.write_text(json.dumps({"count": len(manifest), "items": manifest}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"done: {len(manifest)} icons -> {ASSETS}")
    if len(manifest) < TARGET:
        print(f"WARNING: only {len(manifest)} icons (wanted {TARGET})", file=sys.stderr)
        sys.exit(2)


if __name__ == "__main__":
    main()
