"""Structured output formatters for commitlens."""
from __future__ import annotations
import csv
import io
import json
from .git import Commit, score_commit


def to_json(commits: list[Commit]) -> str:
    output = []
    for c in commits:
        s = score_commit(c)
        output.append({
            "sha": c.sha, "short_sha": c.short_sha,
            "author": c.author, "date": c.date.isoformat(),
            "subject": c.subject, "body": c.body,
            "score": s["overall"], "grade": s["grade"],
            "dimensions": s["dimensions"], "issues": s["issues"],
            "files_changed": c.files_changed,
            "insertions": c.insertions, "deletions": c.deletions,
        })
    return json.dumps(output, indent=2)


def to_csv(commits: list[Commit]) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow([
        "sha", "author", "date", "subject", "score", "grade",
        "conventional", "imperative", "specificity", "length",
        "capitalisation", "punctuation", "body", "files_changed",
        "insertions", "deletions", "issues",
    ])
    for c in commits:
        s = score_commit(c)
        dims = s["dimensions"]
        writer.writerow([
            c.short_sha, c.author, c.date.strftime("%Y-%m-%d"),
            c.subject, s["overall"], s["grade"],
            dims.get("conventional", ""), dims.get("imperative", ""),
            dims.get("specificity", ""), dims.get("length", ""),
            dims.get("capitalisation", ""), dims.get("punctuation", ""),
            dims.get("body", ""), c.files_changed, c.insertions, c.deletions,
            "; ".join(s["issues"]),
        ])
    return buf.getvalue()
