"""Writes the skills gallery in README.md from docs/skills.toml and .claude/skills/.

    uv run python scripts/skills_readme.py           rewrite the gallery
    uv run python scripts/skills_readme.py --check   fail if the README is out of date (the tests run this)

Adding a skill: put its folder in .claude/skills/, add a line to docs/skills.toml, and if it makes a video, save a short
preview as docs/previews/<skill>.webp (240 px wide, no real person without their yes). Then run this script. A folder with no
line in docs/skills.toml still shows up, under "New", with the first sentence of its own description.
"""
import html
import re
import sys
import tomllib
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parents[1]
START, END = "<!-- skills:start (made by scripts/skills_readme.py, do not edit by hand) -->", "<!-- skills:end -->"
COLUMNS = 4


def described(folder: Path) -> str:
    """The first sentence of the skill's own description."""
    m = re.search(r"^description:\s*(.+)$", (folder / "SKILL.md").read_text(encoding="utf-8"), re.M)
    return re.split(r"(?<=[.!?])\s", m.group(1).strip("\"' "))[0][:160] if m else ""


def groups(root: Path) -> List[Dict[str, Any]]:
    """Every group with its skills, in the order of docs/skills.toml."""
    data = tomllib.loads((root / "docs/skills.toml").read_text(encoding="utf-8"))
    folders = {p.parent.name: p.parent for p in sorted((root / ".claude/skills").glob("*/SKILL.md"))}
    listed = {s["id"] for g in data["group"] for s in g["skill"]}
    missing = sorted((listed | set(data["hidden"])) - set(folders))
    if missing:
        sys.exit(f"FAIL: docs/skills.toml names skills that have no folder: {', '.join(missing)}")
    new = [{"id": i, "what": described(folders[i])} for i in folders if i not in listed | set(data["hidden"])]
    return data["group"] + ([{"title": "New", "about": "", "skill": new}] if new else [])


def gallery(root: Path) -> str:
    out: List[str] = []
    found = [{**g, "skill": [{**s, "what": s["what"] + (" *Full repo.*" if s.get("full_repo") else "")} for s in g["skill"]]} for g in groups(root)]
    out.append(f"**{sum(len(g['skill']) for g in found)} skills.** Every preview below was made with the skill under it.")
    for g in found:
        out += ["", f"### {g['title']}"] + (["", g["about"]] if g.get("about") else [])
        shown = [s for s in g["skill"] if (root / f"docs/previews/{s['id']}.webp").exists()]
        rest = [s for s in g["skill"] if s not in shown]
        if shown:
            out += ["", "<table>"]
            for i in range(0, len(shown), COLUMNS):
                out.append("<tr>")
                for s in shown[i:i + COLUMNS]:
                    link, what = f".claude/skills/{s['id']}", html.escape(s["what"], quote=False).replace("*Full repo.*", "<i>Full repo.</i>")
                    by = f'<br><sub>by <a href="{s["url"]}">{html.escape(s["by"])}</a></sub>' if s.get("by") else ""
                    out.append(f'<td width="25%" valign="top"><a href="{link}"><img src="docs/previews/{s["id"]}.webp" width="190" '
                               f'alt="{s["id"]} example"></a><br><a href="{link}"><b>{s["id"]}</b></a><br>{what}{by}</td>')
                out.append("</tr>")
            out.append("</table>")
        if rest:
            out += ["", "| Skill | What it does |", "|---|---|"]
            for s in rest:
                by = f" By [{s['by']}]({s['url']})." if s.get("by") else ""
                out.append(f"| [`{s['id']}`](.claude/skills/{s['id']}) | {s['what'].replace('|', chr(92) + '|')}{by} |")
        if g.get("note"):
            out += ["", g["note"]]
    return "\n".join(out)


def updated(root: Path) -> str:
    text = (root / "README.md").read_text(encoding="utf-8")
    if text.count(START) != 1 or text.count(END) != 1:
        sys.exit("FAIL: README.md needs one skills:start and one skills:end line")
    before, after = text.split(START)[0], text.split(END)[1]
    return f"{before}{START}\n{gallery(root)}\n{END}{after}"


def main() -> None:
    readme = ROOT / "README.md"
    new = updated(ROOT)
    if "--check" in sys.argv:
        if new != readme.read_text(encoding="utf-8"):
            sys.exit("FAIL: the skills in README.md are out of date. Run: uv run python scripts/skills_readme.py")
    else:
        readme.write_text(new, encoding="utf-8")
    print("PASS")


if __name__ == "__main__":
    main()
