"""Per-author commit quality leaderboard."""
from __future__ import annotations
import json
from collections import defaultdict
from rich import box
from rich.panel import Panel
from rich.table import Table
from rich.text import Text
from .git import Commit, score_commit


def build_author_stats(commits: list[Commit]) -> dict[str, dict]:
    """Group commits by author and compute per-author quality stats."""
    groups: dict[str, list[int]] = defaultdict(list)
    issues_map: dict[str, list[str]] = defaultdict(list)
    for commit in commits:
        s = score_commit(commit)
        groups[commit.author].append(s["overall"])
        issues_map[commit.author].extend(s["issues"])
    stats = {}
    for author, scores in groups.items():
        avg = round(sum(scores) / len(scores))
        from collections import Counter
        top_issue = Counter(issues_map[author]).most_common(1)
        stats[author] = {
            "commits": len(scores),
            "avg": avg,
            "min": min(scores),
            "max": max(scores),
            "grade": _grade(avg),
            "top_issue": top_issue[0][0] if top_issue else None,
        }
    return dict(sorted(stats.items(), key=lambda x: (-x[1]["avg"], x[0])))


def _grade(score: int) -> str:
    if score >= 90: return "A"
    if score >= 75: return "B"
    if score >= 60: return "C"
    if score >= 40: return "D"
    return "F"


def _score_color(score: int) -> str:
    if score >= 80: return "green"
    if score >= 60: return "yellow"
    if score >= 40: return "dark_orange"
    return "red"


def _grade_style(grade: str) -> str:
    return {"A": "bold green", "B": "cyan", "C": "yellow", "D": "dark_orange", "F": "bold red"}.get(grade, "white")


def make_author_table(commits: list[Commit]) -> Panel:
    """Rich panel: per-author score leaderboard, ranked by average score."""
    stats = build_author_stats(commits)
    t = Table(box=box.ROUNDED, show_header=True, header_style="bold cyan",
               border_style="dim", expand=True)
    t.add_column("Rank", justify="center", width=5)
    t.add_column("Author", ratio=2)
    t.add_column("Commits", justify="right", width=8)
    t.add_column("Avg Score", justify="center", width=10)
    t.add_column("Grade", justify="center", width=6)
    t.add_column("Min / Max", justify="center", width=10)
    t.add_column("Top Issue", ratio=3, style="dim")
    medals = {1: "#1", 2: "#2", 3: "#3"}
    for rank, (author, s) in enumerate(stats.items(), 1):
        medal = medals.get(rank, str(rank))
        color = _score_color(s["avg"])
        grade_s = _grade_style(s["grade"])
        issue = (s["top_issue"] or "—")[:50]
        t.add_row(
            medal, author, str(s["commits"]),
            f"[{color}]{s['avg']}/100[/{color}]",
            f"[{grade_s}]{s['grade']}[/{grade_s}]",
            f"{s['min']} / {s['max']}", issue,
        )
    return Panel(t, title="[bold cyan]Author Leaderboard[/bold cyan]",
                 border_style="cyan", box=box.ROUNDED)


def authors_to_json(commits: list[Commit]) -> str:
    stats = build_author_stats(commits)
    return json.dumps([{"author": a, **s} for a, s in stats.items()], indent=2)
