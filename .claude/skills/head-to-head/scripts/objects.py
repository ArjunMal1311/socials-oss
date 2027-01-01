#!/usr/bin/env python3
"""Find and download a 3D object to smash. All of them are CC0 from Poly Haven: anyone may use them, without a credit.

    python3 scripts/objects.py find clock telephone camera        # what there is
    python3 scripts/objects.py get alarm_clock_01 --into models   # download one; use it as {"model": "models/alarm_clock_01/alarm_clock_01.gltf"}
"""
import argparse
import json
import re
import urllib.request
from pathlib import Path

API = "https://api.polyhaven.com"


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "head-to-head/1.0 (open-source video skill)"}), timeout=60) as r:
        return r.read()


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("do", choices=["find", "get"])
    p.add_argument("words", nargs="+")
    p.add_argument("--into", default="models")
    a = p.parse_args()
    all_ = json.loads(get(f"{API}/assets?t=models"))
    if a.do == "find":
        for w in a.words:
            hit = [k for k, v in all_.items() if re.search(w, " ".join([k, v.get("name", ""), *v.get("tags", []), *v.get("categories", [])]), re.I)]
            print(f"{w}: {', '.join(sorted(hit)) or 'nothing; try another word for it'}")
        return
    for name in a.words:
        if name not in all_:
            raise SystemExit(f'there is no "{name}". Look with: python3 scripts/objects.py find <word>')
        g = json.loads(get(f"{API}/files/{name}"))["gltf"]["1k"]["gltf"]
        d = Path(a.into, name)
        for path, f in {f"{name}.gltf": g, **g.get("include", {})}.items():
            to = (d / path).resolve()
            if d.resolve() not in to.parents:
                raise SystemExit(f"unexpected file name {path}")
            to.parent.mkdir(parents=True, exist_ok=True)
            to.write_bytes(get(f["url"]))
        print(f"{d}/{name}.gltf  (CC0, https://polyhaven.com/a/{name})")


if __name__ == "__main__":
    main()
