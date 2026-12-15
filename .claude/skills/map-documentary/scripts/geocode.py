"""Find the latitude and longitude of a place so a scene can be put on the map.

    python -I geocode.py "Abbottabad, Pakistan" ["second place" ...]

Asks OpenStreetMap Nominatim (one request a second, as its usage policy asks). Only the place name you type is sent.
Check the answer on a map before you use it: a name can match more than one place, and the first hit is not always the
one the story is about. Zoom 16-17 is street level; 12-13 is a city; 8-9 a region.
"""
import json
import sys
import time
import urllib.parse
import urllib.request

UA = "map-documentary-skill/1.0 (open-source video skill)"


def geocode(q: str, limit: int = 3) -> list[dict]:
    url = "https://nominatim.openstreetmap.org/search?" + urllib.parse.urlencode({"q": q, "format": "json", "limit": limit})
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=30) as r:
        return json.load(r)


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    for k, q in enumerate(sys.argv[1:]):
        if k:
            time.sleep(1.1)
        print(f"# {q}")
        for h in geocode(q):
            print(f'  lat={float(h["lat"]):.5f} lon={float(h["lon"]):.5f}  {h.get("type", "")}: {h["display_name"]}')


if __name__ == "__main__":
    main()
