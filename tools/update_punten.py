"""Haalt mijn puntenkaart op van mijnpuntenkaart.nl en schrijft punten.json.

De website leest punten.json, zodat de puntenkaart op de site altijd klopt.
(De browser mag mijnpuntenkaart.nl niet zelf uitlezen, daarom gaat het zo.)

Gebruik:  python tools/update_punten.py
Draait ook vanzelf: bij start-site.bat, en elke dag via GitHub Actions.
"""
import html
import json
import os
import re
import sys
import urllib.request
from datetime import datetime, timezone

STUDENT = "203370"
URL = f"https://mijnpuntenkaart.nl/student/{STUDENT}/"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "punten.json")


def main():
    req = urllib.request.Request(URL, headers={"User-Agent": "portfolio-puntenkaart/1.0"})
    page = urllib.request.urlopen(req, timeout=20).read().decode("utf-8")

    years = {}
    cell = re.compile(
        r'<td class="gradeMe[^"]*"\s+data-trade_id="\d+"\s+data-trade_name="([^"]*)"\s+'
        r'data-trade_points="([\d.,]+)"\s+data-trade_year="(\d+)">(.*?)</td>', re.S)
    for name, pts, year, inner in cell.findall(page):
        pts = float(pts.replace(",", "."))
        years.setdefault(int(year), []).append({
            "naam": html.unescape(name),
            "punten": int(pts) if pts.is_integer() else pts,
            "klaar": "bi-check-square" in inner,
        })

    def total(tag):
        m = re.search(rf'id="{tag}">([\d.]+)</strong><sub>/(\d+)', page)
        return (float(m.group(1)), int(m.group(2))) if m else (None, None)

    data = {"bijgewerkt": datetime.now(timezone.utc).strftime("%Y-%m-%d"), "jaren": []}
    for y in sorted(years):
        got, mx = total(f"totalYear{y}")
        data["jaren"].append({"jaar": f"Leerjaar {y}", "punten": got, "max": mx, "vakken": years[y]})
    data["totaal"], data["max"] = total("totalTotal")

    if not data["jaren"] or data["totaal"] is None:
        sys.exit("Kon de puntenkaart niet lezen, punten.json is niet aangepast.")
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    print(f"punten.json bijgewerkt: {data['totaal']}/{data['max']}")


if __name__ == "__main__":
    main()
