"""Builds the tracking summary of a profile: the idea funnel, edit rates, timing, how well the hook score
predicts views (Spearman), scripted vs unscripted reels and a by-style breakdown. Rendered to
tracking-<date>.md.
"""
import statistics
from datetime import datetime
from typing import Any, Dict, List, Optional

from socials.reels.tracking.reel_log import parse_number
from socials.reels.tracking.reel_styles import STYLE_DIMENSIONS

MIN_REELS_FOR_VERDICT = 5
TRUSTED_REELS = 10
MIN_GROUP_FOR_LIFT = 3


def _ranks(values: List[float]) -> List[float]:
    """Rank values 1..n, averaging ties (the input to Spearman)."""
    order = sorted(range(len(values)), key=lambda i: values[i])
    ranks = [0.0] * len(values)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and values[order[j + 1]] == values[order[i]]:
            j += 1
        for k in range(i, j + 1):
            ranks[order[k]] = (i + j) / 2 + 1
        i = j + 1
    return ranks


def spearman(xs: List[float], ys: List[float]) -> Optional[float]:
    """Spearman rank correlation of two lists, or None with fewer than 3 pairs or no variation."""
    if len(xs) != len(ys) or len(xs) < 3:
        return None
    rx, ry = _ranks(xs), _ranks(ys)
    mx, my = statistics.fmean(rx), statistics.fmean(ry)
    cov = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    vx = sum((a - mx) ** 2 for a in rx)
    vy = sum((b - my) ** 2 for b in ry)
    if vx == 0 or vy == 0:
        return None
    return round(cov / (vx * vy) ** 0.5, 2)


def _median(values) -> Optional[float]:
    values = [v for v in values if v is not None]
    return round(statistics.median(values), 1) if values else None


def verdict(rho: Optional[float], n: int) -> str:
    """Plain-words reading of a correlation: not enough reels, can't tell, or how well the score predicts
    views, marked early below TRUSTED_REELS.
    """
    if n < MIN_REELS_FOR_VERDICT:
        return f"not enough reels yet ({n}/{MIN_REELS_FOR_VERDICT} minimum, trust it at {TRUSTED_REELS}+)"
    if rho is None:
        return "can't tell — every reel has the same score or the same views"
    if rho >= 0.5:
        text = "strong: higher-scored ideas got more views"
    elif rho >= 0.2:
        text = "weak positive"
    elif rho > -0.2:
        text = "no relationship: the score is not predicting views"
    else:
        text = "inverse: higher-scored ideas did worse"
    return text + (f" (early, n={n})" if n < TRUSTED_REELS else "")


def reel_records(rows: List[Dict[str, str]], metrics_by_id: Dict[str, Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Join the reel log rows with their idea metrics into one record per reel, oldest first."""
    out = []
    for row in rows:
        idea = metrics_by_id.get(row["idea_id"]) if row["idea_id"] else None
        hook = idea.get("hook_score") if idea else None
        total = idea.get("total_score") if idea else None
        saves, shares = parse_number(row["saves"]), parse_number(row["shares"])
        views = parse_number(row["views"])
        saves_shares = None if saves is None and shares is None else (saves or 0) + (shares or 0)
        out.append({
            "post_url": row["post_url"],
            "label": row.get("label") or row["post_url"],
            "keys": row.get("_keys") or [],
            "idea_id": row["idea_id"],
            "short_id": row["idea_id"][:8] if row["idea_id"] else "",
            "core_topic": idea.get("core_topic") if idea else "",
            "posted_on": row["posted_on"],
            "scripted": bool(row["idea_id"]),
            "hook_score": hook if hook is not None else parse_number(row["hook_score"]),
            "total_score": total if total is not None else parse_number(row["total_score"]),
            "edit_pct": idea.get("edit_pct") if idea else None,
            "views": views,
            "saves": saves,
            "shares": shares,
            "saves_shares": saves_shares,
            "saves_shares_per_1k": round(saves_shares / views * 1000, 1) if saves_shares is not None and views else None,
            "comments": parse_number(row["comments"]),
            "follows": parse_number(row["follows"]),
            "three_sec_hold_pct": parse_number(row["three_sec_hold_pct"]),
            "avg_watch_sec": parse_number(row["avg_watch_sec"]),
            "missing": [c for c in ("views", "saves", "shares") if parse_number(row[c]) is None],
            **{dim: row.get(dim) or "" for dim in STYLE_DIMENSIONS},
        })
    return sorted(out, key=lambda r: r["posted_on"] or "9999")


def _predictive(reels: List[Dict[str, Any]], score: str, outcome: str) -> Dict[str, Any]:
    pairs = [(r[score], r[outcome]) for r in reels if r[score] is not None and r[outcome] is not None]
    rho = spearman([p[0] for p in pairs], [p[1] for p in pairs])
    return {"n": len(pairs), "rho": rho, "verdict": verdict(rho, len(pairs))}


def _group(reels: List[Dict[str, Any]]) -> Dict[str, Any]:
    return {
        "n": len(reels),
        "median_views": _median(r["views"] for r in reels),
        "median_saves_shares_per_1k": _median(r["saves_shares_per_1k"] for r in reels),
        "median_follows": _median(r["follows"] for r in reels),
        "median_three_sec_hold_pct": _median(r["three_sec_hold_pct"] for r in reels),
    }


def by_style(reels: List[Dict[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
    """Group reels by each style dimension for the 'By style' table."""
    out = {}
    for dim in STYLE_DIMENSIONS:
        groups: Dict[str, List[Dict[str, Any]]] = {}
        for r in reels:
            if r.get(dim):
                groups.setdefault(r[dim], []).append(r)
        if len(groups) < 2:
            continue
        rows = [{"value": value, **_group(members)} for value, members in groups.items()]
        out[dim] = sorted(rows, key=lambda g: (g["median_views"] is None, -(g["median_views"] or 0)))
    return out


def build_summary(metrics: List[Dict[str, Any]], reel_rows: List[Dict[str, str]], since: datetime) -> Dict[str, Any]:
    """Compute the whole summary from the idea metrics, the reel rows and the window start date."""
    by_id = {m["idea_id"]: m for m in metrics}
    reels = reel_records(reel_rows, by_id)

    window = [m for m in metrics if m["idea_generated_at"] and m["idea_generated_at"] >= since]
    scripts = [m for m in metrics if m["script_generated_at"] and m["script_generated_at"] >= since]
    measured = [m["edit_pct"] for m in scripts if m["edit_pct"] is not None]
    posted_ids = {r["idea_id"] for r in reels if r["idea_id"]}

    scripted, unscripted = _group([r for r in reels if r["scripted"]]), _group([r for r in reels if not r["scripted"]])
    lift = None
    if (scripted["n"] >= MIN_GROUP_FOR_LIFT and unscripted["n"] >= MIN_GROUP_FOR_LIFT
            and scripted["median_views"] is not None and unscripted["median_views"]):
        lift = round(scripted["median_views"] / unscripted["median_views"], 2)

    return {
        "since": since,
        "funnel": {
            "generated": len(window),
            "deleted": sum(m["outcome"] == "deleted" for m in window),
            "scripted": sum(m["outcome"] == "scripted" for m in window),
            "undecided": sum(m["outcome"] == "undecided" for m in window),
            "posted": len(posted_ids & {m["idea_id"] for m in window}),
        },
        "edits": {
            "scripts": len(scripts),
            "measured": len(measured),
            "no_baseline": len(scripts) - len(measured),
            "median_edit_pct": _median(measured),
            "mean_edit_pct": round(statistics.fmean(measured), 1) if measured else None,
            "median_edit_turns": _median(m["edit_turns"] for m in scripts),
        },
        "timing": {
            "median_hours_idea_to_script": _median(m["hours_idea_to_script"] for m in scripts),
            "median_hours_research_to_script": _median(m["hours_research_to_script"] for m in scripts),
            "median_hours_idea_to_final": _median(m["hours_idea_to_final"] for m in scripts),
        },
        "reels": reels,
        "predictive": {
            "hook_vs_views": _predictive(reels, "hook_score", "views"),
            "total_vs_views": _predictive(reels, "total_score", "views"),
            "hook_vs_saves_shares": _predictive(reels, "hook_score", "saves_shares"),
        },
        "scripted_vs_unscripted": {"scripted": scripted, "unscripted": unscripted, "views_lift": lift},
        "by_style": by_style(reels),
        "styled_reels": sum(1 for r in reels if any(r.get(d) for d in STYLE_DIMENSIONS)),
        "scripts": scripts,
    }


def _fmt(value, suffix: str = "") -> str:
    if value is None:
        return "—"
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return f"{value}{suffix}"


def render_markdown(profile: str, s: Dict[str, Any], today: str) -> str:
    """The summary as markdown: funnel, edits, timing, prediction check, scripted vs unscripted and styles."""
    f, e, t, p, g = s["funnel"], s["edits"], s["timing"], s["predictive"], s["scripted_vs_unscripted"]
    lines = [
        f"# Tracking: {profile}, {today}",
        f"Window: ideas and scripts since {s['since']:%Y-%m-%d}. Reels: every row in reels.csv.",
        "",
        "## Is the hook score predictive?",
        f"- Hook score vs views: rho {_fmt(p['hook_vs_views']['rho'])}, n={p['hook_vs_views']['n']}: {p['hook_vs_views']['verdict']}",
        f"- Total score vs views: rho {_fmt(p['total_vs_views']['rho'])}, n={p['total_vs_views']['n']}: {p['total_vs_views']['verdict']}",
        f"- Hook score vs saves+shares: rho {_fmt(p['hook_vs_saves_shares']['rho'])}, n={p['hook_vs_saves_shares']['n']}: {p['hook_vs_saves_shares']['verdict']}",
        "",
        "## Scripted vs unscripted reels",
        "| | n | median views | saves+shares / 1k views | follows | 3-sec hold |",
        "|---|---|---|---|---|---|",
    ]
    for name in ("scripted", "unscripted"):
        grp = g[name]
        lines.append(f"| {name} | {grp['n']} | {_fmt(grp['median_views'])} | {_fmt(grp['median_saves_shares_per_1k'])} "
                     f"| {_fmt(grp['median_follows'])} | {_fmt(grp['median_three_sec_hold_pct'], '%')} |")
    lines.append("")
    lines.append(f"Views lift (scripted ÷ unscripted median): **{_fmt(g['views_lift'], 'x')}**" if g["views_lift"] is not None
                 else f"Views lift: needs {MIN_GROUP_FOR_LIFT}+ reels in each group. Log unscripted reels too (leave idea_id blank).")

    lines += ["", "## By style",
              "Groups under 3 reels are hints, not patterns. Change one thing per reel to tell which one mattered."]
    if not s["by_style"]:
        lines.append(f"Not enough variety yet: {s['styled_reels']} of {len(s['reels'])} reels have a style, and no "
                     "dimension has two different values. Log --style (and the audit's hook type/structure/shape).")
    for dim, groups in s["by_style"].items():
        lines += ["", f"**{dim.replace('_', ' ')}**", "",
                  "| value | n | median views | saves+shares / 1k | 3-sec hold | follows |", "|---|---|---|---|---|---|"]
        for g in groups:
            lines.append(f"| {g['value']} | {g['n']} | {_fmt(g['median_views'])} | {_fmt(g['median_saves_shares_per_1k'])} "
                         f"| {_fmt(g['median_three_sec_hold_pct'], '%')} | {_fmt(g['median_follows'])} |")

    lines += ["", "## Reels", "| posted | idea | hook | total | edit % | views | saves+shares | per 1k | follows | 3-sec | avg watch |",
              "|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in s["reels"]:
        lines.append(
            f"| {r['posted_on'] or '—'} | {r['short_id'] or 'unscripted'} | {_fmt(r['hook_score'])} | {_fmt(r['total_score'])} "
            f"| {_fmt(r['edit_pct'], '%')} | {_fmt(r['views'])} | {_fmt(r['saves_shares'])} | {_fmt(r['saves_shares_per_1k'])} "
            f"| {_fmt(r['follows'])} | {_fmt(r['three_sec_hold_pct'], '%')} | {_fmt(r['avg_watch_sec'], 's')} |"
        )
    if not s["reels"]:
        lines.append("| (no reels logged yet: `./socials utils <profile> tracking add <post_url> --idea <id> --views N ...`) |||||||||||")
    missing = [r for r in s["reels"] if r["missing"]]
    if missing:
        lines += ["", "Still to fill in from Insights:"]
        for r in missing:
            line = f"- {r['label'] or r['short_id']}: {', '.join(r['missing'])}"
            if len(r["missing"]) == 3 and r["keys"]:
                line += f" (keys on this line: {', '.join(r['keys'])})"
            lines.append(line)

    lines += [
        "", "## Idea → script",
        f"- Ideas generated: {f['generated']}; deleted {f['deleted']}, scripted {f['scripted']}, undecided {f['undecided']}, posted {f['posted']}",
        f"- Script edit rate: median {_fmt(e['median_edit_pct'], '%')}, mean {_fmt(e['mean_edit_pct'], '%')} "
        f"over {e['measured']} of {e['scripts']} scripts ({e['no_baseline']} predate the draft snapshot)"
        + (f"; median content-changing edit turns {_fmt(e['median_edit_turns'])}" if e["median_edit_turns"] else ""),
        f"- Median hours: idea → script {_fmt(t['median_hours_idea_to_script'])}, research saved → script "
        f"{_fmt(t['median_hours_research_to_script'])}, idea → last edit {_fmt(t['median_hours_idea_to_final'])}",
    ]
    if s["scripts"]:
        lines += ["", "| script | idea | hook | total | edit % | Aria edits | idea → script (h) |", "|---|---|---|---|---|---|---|"]
        for m in sorted(s["scripts"], key=lambda m: m["script_generated_at"]):
            lines.append(f"| {m['script_generated_at']:%m-%d} | {m['short_id']} {m['core_topic'][:40]} | {_fmt(m['hook_score'])} "
                         f"| {_fmt(m['total_score'])} | {_fmt(m['edit_pct'], '%')} | {m['edit_turns']} | {_fmt(m['hours_idea_to_script'])} |")
    return "\n".join(lines) + "\n"


COMPARE_METRICS = [
    ("views", "views", ""),
    ("three_sec_hold_pct", "3-sec hold", "%"),
    ("avg_watch_sec", "avg watch", "s"),
    ("saves_shares_per_1k", "saves+shares / 1k views", ""),
    ("shares", "shares", ""),
    ("saves", "saves", ""),
    ("follows", "follows", ""),
]


def compare_reel(reels: List[Dict[str, Any]], target: Dict[str, Any]) -> Dict[str, Any]:
    """Place one reel against all the others on each compare metric."""
    others = [r for r in reels if r is not target]
    rows = []
    for key, label, unit in COMPARE_METRICS:
        value = target.get(key)
        pool = [r[key] for r in others if r.get(key) is not None]
        rank = None if value is None else 1 + sum(1 for v in pool if v > value)
        rows.append({"key": key, "label": label, "unit": unit, "value": value,
                     "others_median": _median(pool), "n_others": len(pool), "rank": rank,
                     "of": len(pool) + 1 if value is not None else None})
    return {"reel": target, "n_reels": len(reels), "metrics": rows}


def render_compare(c: Dict[str, Any]) -> str:
    """The comparison of one reel as a markdown table."""
    r = c["reel"]
    head = (f"{r['label'] or r['post_url']} — posted {r['posted_on'] or '?'}, "
            + (f"idea {r['short_id']} (hook {_fmt(r['hook_score'])}, total {_fmt(r['total_score'])}, "
               f"edit {_fmt(r['edit_pct'], '%')})" if r["scripted"] else "unscripted"))
    style = " · ".join(f"{d.replace('_', ' ')} {r[d]}" for d in STYLE_DIMENSIONS if r.get(d))
    lines = [head] + ([f"Style: {style}"] if style else []) + [f"Compared with the other {c['n_reels'] - 1} logged reels:", "",
             "| metric | this reel | others' median | rank |", "|---|---|---|---|"]
    for m in c["metrics"]:
        rank = f"{m['rank']} of {m['of']}" if m["rank"] is not None else "—"
        lines.append(f"| {m['label']} | {_fmt(m['value'], m['unit'])} | "
                     f"{_fmt(m['others_median'], m['unit'])} (n={m['n_others']}) | {rank} |")
    return "\n".join(lines) + "\n"
