#!/usr/bin/env python3
"""Find old pictures, old films and 3D objects that anyone may use, and note where each one came from.

    python3 scripts/find.py pictures "Category:Movie cameras" --into pics          # everything free in one Wikimedia Commons category
    python3 scripts/find.py pictures "Category:Images from Unsplash" --only "phone|camera" --into pics    # modern colour photos, CC0, picked by title
    python3 scripts/find.py pictures "box camera" --into pics                      # search Commons, then Openverse, then the Cleveland Museum of Art
    python3 scripts/find.py take found/box-camera-3.jpg --into pics --name kodak   # copy the one you chose, with its source note
    python3 scripts/find.py films "typewriter" "newsreel cameraman"                # archive.org, Prelinger films marked public domain
    python3 scripts/find.py peek SpotNews1937                                      # one picture with 48 moments of that film
    python3 scripts/find.py cut SpotNews1937 --at 212 --seconds 4 --into clips     # keep only those seconds
    python3 scripts/find.py objects camera television                              # Poly Haven 3D models (CC0)
    python3 scripts/find.py object Camera_01 --into models                         # download one of them

Every download adds a line to SOURCES.json next to it. Look at each picture before you use it: the licence field on a page is
filled in by people and can be wrong. Python 3.9+; `peek` and `cut` need ffmpeg. The archives refuse fast callers, so this
asks for one thing at a time and waits when told to. Openverse gives 10 searches a day without an account and Commons search is
often too busy to answer; categories always work, so look up a good category name on commons.wikimedia.org first.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

AGENT = {"User-Agent": "launch-film/1.0 (open-source video skill; one request at a time)"}
FREE = re.compile(r"public domain|^cc0|^pd\b|no restrictions", re.I)
CACHE = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "launch-film"
_last = {}


def get(url, tries=5):
    host = urllib.parse.urlparse(url).netloc
    for n in range(tries):
        time.sleep(max(0, _last.get(host, 0) + (3.2 if "openverse" in host else .6) - time.time()))
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=AGENT), timeout=60) as r:
                _last[host] = time.time()
                return r.read()
        except urllib.error.HTTPError as e:
            _last[host] = time.time()
            if e.code not in (429, 500, 502, 503, 504) or n == tries - 1:
                raise
            wait = e.headers.get("Retry-After", "")
            wait = int(wait) if wait.isdigit() else 4 * 2 ** n
            if wait > 60:
                raise                                             # a daily limit: say so instead of sitting there
            print(f"  {host} asks for a pause of {wait} s", flush=True)
            time.sleep(wait)
        except (urllib.error.URLError, TimeoutError):
            if n == tries - 1:
                raise
            time.sleep(3 * (n + 1))


def api(url, **q):
    return json.loads(get(url + "?" + urllib.parse.urlencode(q, doseq=True)))


def note(folder, name, **row):
    f = Path(folder) / "SOURCES.json"
    rows = json.loads(f.read_text()) if f.exists() else {}
    rows[name] = row
    f.write_text(json.dumps(rows, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:40]


def board(rows, out, label=None):
    """Numbered pictures on one sheet, so an agent can look at all of them at once."""
    if not rows:
        return
    cmd = ["ffmpeg", "-v", "error", "-y"]
    for f in rows:
        cmd += ["-i", str(f)]
    fc = "".join(f"[{i}:v]scale=300:220:force_original_aspect_ratio=decrease,pad=300:220:(ow-iw)/2:(oh-ih)/2:color=0x222222,setsar=1,"
                 f"drawtext=text='{i}':x=5:y=5:fontsize=30:fontcolor=lime:box=1:boxcolor=black[v{i}];" for i in range(len(rows)))
    if len(rows) == 1:
        fc = fc.rstrip(";").replace("[v0]", "")
    else:
        spots = "|".join(f"{i % 6 * 300}_{i // 6 * 220}" for i in range(len(rows)))
        fc += "".join(f"[v{i}]" for i in range(len(rows))) + f"xstack=inputs={len(rows)}:layout={spots}:fill=0x222222"
    subprocess.run([*cmd, "-filter_complex", fc, "-frames:v", "1", str(out)], check=True)
    print("look at:", out)


def commons(q, width, only=None):
    """A search, or the files of a category when the words start with "Category:"."""
    ask = dict(generator="search", gsrsearch=f"{q} filetype:bitmap", gsrnamespace=6, gsrlimit=40)
    if q.lower().startswith("category:"):
        cat = "Category:" + q.split(":", 1)[1].strip()
        ask = dict(generator="categorymembers", gcmtitle=cat, gcmtype="file", gcmlimit=200)
        if only:                                                  # a big category: read the titles first, 500 at a time
            names, more = [], {}
            for _ in range(20):
                r = api("https://commons.wikimedia.org/w/api.php", action="query", format="json", list="categorymembers", cmtitle=cat, cmtype="file", cmlimit=500, cmprop="title", **more)
                names += [m["title"] for m in r.get("query", {}).get("categorymembers", []) if re.search(only, m["title"][5:], re.I)]
                more = r.get("continue")
                if not more:
                    break
            print(f"  {len(names)} titles in {cat} have {only}")
            if not names:
                return
            ask = dict(titles="|".join(names[:: max(1, -(-len(names) // 50))][:50]))
    r = api("https://commons.wikimedia.org/w/api.php", action="query", format="json", prop="imageinfo", iiprop="url|size|extmetadata", iiurlwidth=1920,
            iiextmetadatafilter="LicenseShortName|DateTimeOriginal", **ask)
    if "error" in r:
        print(f"  Wikimedia Commons did not answer: {r['error'].get('info', '')}")
        return
    for x in sorted(r.get("query", {}).get("pages", {}).values(), key=lambda x: x.get("index", 0)):
        if not x.get("imageinfo") or not re.search(r"\.(jpe?g|png|tiff?)$", x["title"], re.I):
            continue
        i = x["imageinfo"][0]
        m = i.get("extmetadata", {})
        lic = m.get("LicenseShortName", {}).get("value", "")
        if FREE.search(lic) and i["width"] >= width:
            yield dict(title=x["title"][5:], licence=lic, page=i["descriptionurl"], url=i["thumburl"] if i["width"] > 1920 else i["url"],
                       when=re.sub(r"<[^>]+>", "", m.get("DateTimeOriginal", {}).get("value", ""))[:40])


def openverse(q, width):
    """Openverse indexes Flickr Commons, museums and Wikimedia Commons. pdm = public domain mark."""
    r = api("https://api.openverse.org/v1/images/", q=q, license="pdm,cc0", page_size=20, mature="false")
    for x in r["results"]:
        if (x.get("width") or width) >= width:
            yield dict(title=x.get("title") or "?", licence={"pdm": "Public domain"}.get(x["license"], "CC0"), page=x["foreign_landing_url"], url=x["url"], when="")


def cleveland(q, width):
    """The Cleveland Museum of Art: paintings, prints and photographs, all CC0."""
    r = api("https://openaccess-api.clevelandart.org/api/artworks/", q=q, cc0=1, has_image=1, limit=20, fields="title,creation_date,url,images,share_license_status")
    for x in r["data"]:
        i = (x.get("images") or {}).get("print") or {}
        if x.get("share_license_status") == "CC0" and int(i.get("width") or 0) >= width:
            yield dict(title=x["title"], licence="CC0", page=x["url"], url=i["url"], when=x.get("creation_date") or "")


def why(cat):
    """A category gave nothing: say whether it exists, and what is inside it."""
    ask = dict(action="query", format="json")
    x = next(iter(api("https://commons.wikimedia.org/w/api.php", prop="categoryinfo", titles=cat, **ask)["query"]["pages"].values()))
    if "missing" in x:
        r = api("https://commons.wikimedia.org/w/api.php", list="search", srnamespace=14, srlimit=8, srsearch=cat.split(":", 1)[1], **ask)
        print("  there is no category with this name. Like it: " + (", ".join(i["title"] for i in r.get("query", {}).get("search", [])) or "nothing"))
        return
    i = x.get("categoryinfo", {})
    r = api("https://commons.wikimedia.org/w/api.php", list="categorymembers", cmtitle=cat, cmtype="subcat", cmlimit=30, **ask)
    print(f"  it has {i.get('files', 0)} files, but none that is free and large enough. Categories inside it: " + (", ".join(m["title"] for m in r["query"]["categorymembers"]) or "none"))


def pictures(a):
    into = Path(a.into)
    into.mkdir(parents=True, exist_ok=True)
    for q in a.words:
        got, seen = [], set()
        for source in (commons,) if q.lower().startswith("category:") else (commons, openverse, cleveland):
            if len(got) >= a.count:
                break
            try:
                for x in source(q, a.width, a.only) if source is commons else source(q, a.width):
                    if x["page"] in seen or x["title"] in seen or (a.only and not re.search(a.only, x["title"], re.I)):
                        continue
                    seen |= {x["page"], x["title"]}
                    f = into / f"{slug(q)}-{len(got)}.jpg"
                    try:
                        raw = get(x["url"], tries=2)
                    except (urllib.error.URLError, TimeoutError, OSError) as e:
                        print(f"  skipped {x['title'][:50]}: {e}")
                        continue
                    subprocess.run(["ffmpeg", "-v", "fatal", "-y", "-i", "-", "-vf", "scale='min(2400,iw)':-2", "-q:v", "2", str(f)], input=raw)
                    if not f.exists():
                        continue
                    note(into, f.name, what=x["title"], when=x["when"], licence=x["licence"], page=x["page"])
                    got.append(f)
                    print(f"  {f.name}  {x['licence']}  {x['when']}  {x['title'][:80]}")
                    if len(got) >= a.count:
                        break
            except (urllib.error.URLError, TimeoutError) as e:
                wait = (getattr(e, "headers", None) or {}).get("Retry-After", "")
                print(f"  {source.__name__} did not answer: {e}" + (f". Its limit is used up; it answers again in {int(wait) / 3600:.0f} hours" if wait.isdigit() and int(wait) > 3600 else ""))
        print(f"{q}: {len(got)} pictures")
        if not got and q.lower().startswith("category:"):
            why(q)
        board(got, into / f"_{slug(q)}.png")


def take(a):
    Path(a.into).mkdir(parents=True, exist_ok=True)
    for w in a.words:
        f = Path(w)
        row = json.loads((f.parent / "SOURCES.json").read_text(encoding="utf-8"))[f.name]
        name = f"{a.name or f.stem}{f.suffix}"
        shutil.copy(f, Path(a.into) / name)
        note(a.into, name, **row)
        print(Path(a.into) / name)


def films(a):
    for q in a.words:
        r = api("https://archive.org/advancedsearch.php", q=f"collection:prelinger AND mediatype:movies AND licenseurl:*publicdomain* AND (title:({q}) OR description:({q}) OR subject:({q}))",
                **{"fl[]": ["identifier", "title", "year", "description"]}, rows=a.count, output="json")
        print(f"== {q}")
        for d in r["response"]["docs"]:
            about = d.get("description", "")
            about = re.sub(r"<[^>]+>|\s+", " ", " ".join(about) if isinstance(about, list) else about)
            best = mp4(api(f"https://archive.org/metadata/{d['identifier']}"))
            size = f"{int(best.get('size', 0)) / 1e6:.0f} MB, {float(best.get('length', 0)) / 60:.0f} min" if best else "no MP4"
            print(f"  {d['identifier']}  {d.get('year', '')}  {size}  {d['title'][:70]}  | {about[:140]}", flush=True)
        if not r["response"]["docs"]:
            print("  nothing. These films are described in broad words: try radio, sound, office, factory, and --count 25")


def mp4(m):
    """The sharpest MP4 of a film that is not a giant; of two that are as sharp, the smaller."""
    films = [f for f in m.get("files", []) if f["name"].lower().endswith(".mp4")]
    return max(films, key=lambda f: (int(f.get("size", 0)) < 250e6, min(480, int(f.get("height") or 0)), -int(f.get("size", 0)))) if films else None


def film(name):
    """The film's details and a copy on this computer. It is downloaded once: jumping around in it over the network takes minutes."""
    m = api(f"https://archive.org/metadata/{name}")
    if "metadata" not in m:
        sys.exit(f"archive.org has no film called {name}")
    lic = m["metadata"].get("licenseurl", "")
    if "publicdomain" not in lic:
        sys.exit(f"{name} is not marked public domain ({lic or 'no licence given'}). Pick another film.")
    best = mp4(m)
    if not best:
        sys.exit(f"{name} has no MP4")
    CACHE.mkdir(parents=True, exist_ok=True)
    here = CACHE / f"{slug(name)}.mp4"
    if not here.exists():
        url = f"https://archive.org/download/{name}/{urllib.parse.quote(best['name'])}"
        size, done, t0, told = int(best.get("size", 0)), 0, time.time(), 0
        print(f"downloading {name}, {size / 1e6:.0f} MB. The archive is slow; other work can go on meanwhile", flush=True)
        part = here.with_suffix(".part")
        with urllib.request.urlopen(urllib.request.Request(url, headers=AGENT), timeout=60) as r, part.open("wb") as f:
            while piece := r.read(1 << 18):
                f.write(piece)
                done += len(piece)
                if time.time() - told > 20 and size:
                    told = time.time()
                    print(f"  {done * 100 // size} percent, about {(told - t0) / done * (size - done) / 60:.0f} min left", flush=True)
        part.rename(here)
    return m["metadata"], here


def seconds(f):
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(f)], capture_output=True, text=True, check=True).stdout)


def peek(a):
    for name in a.words:
        meta, f = film(name)
        d = seconds(f)
        a0, z0 = a.start or 0, min(d, a.end or d)
        step = (z0 - a0) / 48
        out = f"{name}{f'-{a0:.0f}' if a0 else ''}.jpg"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(a0), "-i", str(f), "-t", str(z0 - a0), "-vf",
                        f"select='isnan(prev_selected_t)+gte(t-prev_selected_t,{step:.4f})',scale=300:220:force_original_aspect_ratio=decrease,pad=300:220,setsar=1,"
                        f"drawtext=text='%{{eif\\:t+{a0}\\:d}} s':x=5:y=5:fontsize=26:fontcolor=lime:box=1:boxcolor=black,tile=8x6",
                        "-frames:v", "1", out], check=True)
        print(f"look at: {out}  ({meta.get('title')}, {meta.get('year', '?')}, {d:.0f} s; pictures are {step:.1f} s apart)")


def cut(a):
    into = Path(a.into)
    into.mkdir(parents=True, exist_ok=True)
    meta, f = film(a.words[0])
    out = into / f"{a.name or slug(a.words[0]) + '-' + str(round(a.at))}.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(a.at), "-i", str(f), "-t", str(a.seconds), "-an", "-vf", "yadif=deint=interlaced",
                    "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p", str(out)], check=True)
    note(into, out.name, what=meta.get("title"), when=meta.get("year", ""), licence="Public domain", page=f"https://archive.org/details/{a.words[0]}", at=a.at)
    print(out)


def objects(a):
    d = api("https://api.polyhaven.com/assets", t="models")
    for q in a.words:
        hits = [k for k, v in d.items() if q.lower() in (k + " " + v["name"] + " " + " ".join(v.get("tags", []))).lower()]
        print(f"== {q}: " + (", ".join(hits) or "nothing"))


def object_(a):
    for name in a.words:
        g = api(f"https://api.polyhaven.com/files/{name}")["gltf"]["1k"]["gltf"]
        d = Path(a.into) / name
        d.mkdir(parents=True, exist_ok=True)
        (d / f"{name}.gltf").write_bytes(get(g["url"]))
        size = 0
        for rel, x in g["include"].items():
            f = (d / rel).resolve()
            if d.resolve() not in f.parents:
                sys.exit(f"odd file name in {name}: {rel}")
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_bytes(get(x["url"]))
            size += x["size"]
        note(a.into, name, what=name.replace("_", " "), licence="CC0", page=f"https://polyhaven.com/a/{name}")
        print(f"{d}/{name}.gltf  ({size / 1e6:.1f} MB)")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("what", choices=["pictures", "take", "films", "peek", "cut", "objects", "object"])
    p.add_argument("words", nargs="+")
    p.add_argument("--into", default=".")
    p.add_argument("--count", type=int, default=8)
    p.add_argument("--width", type=int, default=1000, help="smallest picture to keep, in pixels")
    p.add_argument("--only", help="keep a picture only when its title has this, such as \"Unsplash|1930\"")
    p.add_argument("--at", type=float, default=0)
    p.add_argument("--seconds", type=float, default=4)
    p.add_argument("--start", type=float)
    p.add_argument("--end", type=float)
    p.add_argument("--name")
    a = p.parse_args()
    {"pictures": pictures, "take": take, "films": films, "peek": peek, "cut": cut, "objects": objects, "object": object_}[a.what](a)


if __name__ == "__main__":
    main()
