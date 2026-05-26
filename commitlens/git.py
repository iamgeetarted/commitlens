"""Async git log extraction for commitlens."""

from __future__ import annotations

import asyncio
import re
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path


@dataclass
class Commit:
    sha: str
    short_sha: str
    author: str
    date: datetime
    subject: str
    body: str = ""
    files_changed: int = 0
    insertions: int = 0
    deletions: int = 0

    @property
    def message(self) -> str:
        return f"{self.subject}\n\n{self.body}".strip()


_CONVENTIONAL_RE = re.compile(
    r'^(?P<type>feat|fix|docs|style|refactor|perf|test|chore|build|ci|revert)'
    r'(?:\((?P<scope>[^)]+)\))?(?P<breaking>!)?:\s+(?P<desc>.+)$',
    re.IGNORECASE,
)

_IMPERATIVE_STARTERS = frozenset({
    'add', 'fix', 'update', 'remove', 'delete', 'refactor', 'improve',
    'implement', 'introduce', 'move', 'rename', 'extract', 'merge',
    'bump', 'migrate', 'drop', 'revert', 'enable', 'disable', 'replace',
    'optimize', 'simplify', 'clean', 'use', 'make', 'set', 'change',
    'support', 'handle', 'allow', 'prevent', 'ensure', 'apply',
    'resolve', 'expose', 'wrap', 'split', 'consolidate', 'decouple',
    'wire', 'patch', 'port', 'integrate', 'upgrade', 'downgrade',
    'switch', 'convert', 'restore', 'deprecate', 'document', 'test',
    'enforce', 'validate', 'initialize', 'register', 'unregister',
    'configure', 'load', 'unload', 'parse', 'format', 'serialize',
    'deserialize', 'inject', 'mock', 'stub', 'extend', 'override',
    'reduce', 'increase', 'propagate', 'complete', 'skip', 'retry',
})

_PAST_TENSE_RE = re.compile(
    r'^(added|fixed|updated|removed|deleted|refactored|improved|implemented|'
    r'introduced|moved|renamed|extracted|merged|bumped|migrated|dropped|'
    r'reverted|enabled|disabled|replaced|optimized|simplified|cleaned|used|'
    r'made|changed|supported|handled|allowed|prevented|ensured|applied)',
    re.IGNORECASE,
)


async def get_commits(
    repo_path: str | Path = '.',
    limit: int = 50,
    branch: str = 'HEAD',
    since: str | None = None,
    author: str | None = None,
) -> list[Commit]:
    """Fetch git commits asynchronously using subprocess."""
    sep = '\x1f'
    fmt = sep.join(['%H', '%h', '%an', '%aI', '%s', '%b'])

    cmd = ['git', 'log', f'--format={fmt}', f'-n{limit}', branch]
    if since:
        cmd += [f'--since={since}']
    if author:
        cmd += [f'--author={author}']

    proc = await asyncio.create_subprocess_exec(
        *cmd,
        cwd=str(repo_path),
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    stdout, stderr = await proc.communicate()

    if proc.returncode != 0:
        raise RuntimeError(f"git log failed: {stderr.decode().strip()}")

    commits: list[Commit] = []
    for line in stdout.decode(errors='replace').strip().splitlines():
        parts = line.split(sep)
        if len(parts) < 5:
            continue
        sha, short_sha, author_name, date_str, subject = parts[:5]
        body = parts[5] if len(parts) > 5 else ''
        try:
            dt = datetime.fromisoformat(date_str)
        except ValueError:
            dt = datetime.now()
        commits.append(Commit(
            sha=sha,
            short_sha=short_sha,
            author=author_name,
            date=dt,
            subject=subject.strip(),
            body=body.strip(),
        ))

    # Enrich with diff stats concurrently
    if commits:
        await _enrich_stats(commits, repo_path)

    return commits


async def _stat_one(commit: Commit, repo_path: str | Path) -> None:
    """Fill in files_changed, insertions, deletions for a single commit."""
    proc = await asyncio.create_subprocess_exec(
        'git', 'show', '--stat', '--format=', commit.sha,
        cwd=str(repo_path),
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.DEVNULL,
    )
    stdout, _ = await proc.communicate()
    text = stdout.decode(errors='replace')
    m = re.search(r'(\d+) files? changed(?:, (\d+) insertions?\(\+\))?(?:, (\d+) deletions?\(-\))?', text)
    if m:
        commit.files_changed = int(m.group(1))
        commit.insertions = int(m.group(2) or 0)
        commit.deletions = int(m.group(3) or 0)


async def _enrich_stats(commits: list[Commit], repo_path: str | Path) -> None:
    """Enrich up to 20 most recent commits with diff stats concurrently."""
    async with asyncio.TaskGroup() as tg:
        for commit in commits[:20]:
            tg.create_task(_stat_one(commit, repo_path))


def score_commit(commit: Commit) -> dict:
    """
    Heuristically score a commit message on several quality dimensions.

    Returns a dict with dimension scores (0-10) and an overall 0-100 score.
    """
    subject = commit.subject.strip()
    scores: dict[str, int] = {}
    issues: list[str] = []

    # 1. Length (subject should be 10-72 chars)
    length = len(subject)
    if 20 <= length <= 50:
        scores['length'] = 10
    elif 10 <= length <= 72:
        scores['length'] = 7
    elif length < 10:
        scores['length'] = 2
        issues.append(f'Subject too short ({length} chars)')
    else:
        scores['length'] = 4
        issues.append(f'Subject too long ({length} chars, aim for ≤72)')

    # 2. Conventional Commits format
    if _CONVENTIONAL_RE.match(subject):
        scores['conventional'] = 10
    elif ':' in subject:
        scores['conventional'] = 5
        issues.append('Prefix exists but not a standard Conventional Commit type')
    else:
        scores['conventional'] = 0
        issues.append('No Conventional Commit prefix (e.g. "feat:", "fix:")')

    # 3. Imperative mood — check the description word, skipping Conventional prefix
    conv_m = _CONVENTIONAL_RE.match(subject)
    if conv_m:
        desc_words = conv_m.group('desc').split()
        first_desc_word = desc_words[0] if desc_words else ''
    else:
        first_desc_word = subject.split()[0].rstrip(':') if subject else ''

    if first_desc_word.lower() in _IMPERATIVE_STARTERS:
        scores['imperative'] = 10
    elif _PAST_TENSE_RE.match(first_desc_word):
        scores['imperative'] = 2
        issues.append(f'Use imperative mood in description: "{first_desc_word}" → e.g. "{first_desc_word.rstrip("d")}"')
    else:
        scores['imperative'] = 5

    # 4. Capitalisation
    if subject and subject[0].isupper():
        # Check after "type: " prefix if conventional
        m = _CONVENTIONAL_RE.match(subject)
        if m:
            desc = m.group('desc')
            scores['capitalisation'] = 10 if desc and desc[0].islower() else 7
        else:
            scores['capitalisation'] = 5
            issues.append('Subject should start lowercase after "type: " prefix')
    elif subject and subject[0].islower():
        m = _CONVENTIONAL_RE.match(subject)
        scores['capitalisation'] = 10 if m else 7
    else:
        scores['capitalisation'] = 5

    # 5. No trailing period
    if subject.endswith('.'):
        scores['punctuation'] = 2
        issues.append('Remove trailing period from subject')
    else:
        scores['punctuation'] = 10

    # 6. Has body for large diffs
    total_lines = commit.insertions + commit.deletions
    if total_lines > 100 and not commit.body:
        scores['body'] = 3
        issues.append(f'Large diff ({total_lines} lines) — add a body explaining WHY')
    elif commit.body:
        scores['body'] = 10
    else:
        scores['body'] = 8

    # 7. No generic messages
    generic = frozenset({'wip', 'fix', 'update', 'changes', 'misc', 'stuff', 'temp', 'test'})
    if subject.lower().strip().rstrip('.') in generic:
        scores['specificity'] = 0
        issues.append(f'Vague message: "{subject}" — be specific about what changed')
    elif len(set(subject.lower().split())) < 3:
        scores['specificity'] = 4
        issues.append('Message is very short — add more context')
    else:
        scores['specificity'] = 10

    dim_weights = {
        'length': 1,
        'conventional': 2,
        'imperative': 2,
        'capitalisation': 1,
        'punctuation': 1,
        'body': 1,
        'specificity': 2,
    }
    weighted_sum = sum(scores[k] * dim_weights[k] for k in scores)
    total_weight = sum(dim_weights.values())
    overall = round(weighted_sum / total_weight * 10)

    return {
        'overall': overall,
        'dimensions': scores,
        'issues': issues,
        'grade': _grade(overall),
    }


def _grade(score: int) -> str:
    if score >= 90:
        return 'A'
    if score >= 75:
        return 'B'
    if score >= 60:
        return 'C'
    if score >= 40:
        return 'D'
    return 'F'
