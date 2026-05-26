"""Rich display components for commitlens."""

from __future__ import annotations

from datetime import datetime

from rich.console import Console
from rich.layout import Layout
from rich.panel import Panel
from rich.table import Table, box
from rich.text import Text
from rich.align import Align

from .git import Commit, score_commit


console = Console()


def _score_color(score: int) -> str:
    if score >= 80:
        return 'green'
    if score >= 60:
        return 'yellow'
    if score >= 40:
        return 'dark_orange'
    return 'red'


def _grade_style(grade: str) -> str:
    return {'A': 'bold green', 'B': 'cyan', 'C': 'yellow', 'D': 'dark_orange', 'F': 'bold red'}.get(grade, 'white')


def make_commit_table(commits: list[Commit], show_scores: bool = True) -> Table:
    """Build the main commit quality table."""
    t = Table(
        box=box.ROUNDED,
        show_header=True,
        header_style='bold cyan',
        border_style='dim',
        expand=True,
    )
    t.add_column('SHA', style='dim', width=8, no_wrap=True)
    t.add_column('Author', style='dim', width=14, no_wrap=True)
    t.add_column('Date', style='dim', width=11, no_wrap=True)
    t.add_column('Subject', style='white', ratio=3)
    if show_scores:
        t.add_column('Score', justify='center', width=7)
        t.add_column('Grade', justify='center', width=6)
        t.add_column('Issues', style='dim', ratio=1)

    for commit in commits:
        date_str = commit.date.strftime('%Y-%m-%d')
        if show_scores:
            scored = score_commit(commit)
            score = scored['overall']
            grade = scored['grade']
            color = _score_color(score)
            issues_str = '; '.join(scored['issues'][:2])
            if len(scored['issues']) > 2:
                issues_str += f' (+{len(scored["issues"]) - 2})'
            t.add_row(
                commit.short_sha,
                commit.author[:13],
                date_str,
                commit.subject,
                f'[{color}]{score}[/{color}]',
                f'[{_grade_style(grade)}]{grade}[/{_grade_style(grade)}]',
                issues_str,
            )
        else:
            t.add_row(commit.short_sha, commit.author[:13], date_str, commit.subject)

    return t


def make_score_detail_panel(commit: Commit) -> Panel:
    """Build a detailed score breakdown panel for a single commit."""
    scored = score_commit(commit)
    score = scored['overall']
    grade = scored['grade']
    color = _score_color(score)
    dims = scored['dimensions']

    t = Table(box=box.SIMPLE, show_header=False, pad_edge=False)
    t.add_column('Dimension', style='cyan')
    t.add_column('Score', justify='right', width=5)
    t.add_column('', style='dim', width=12)

    DIM_LABELS = {
        'conventional': 'Conventional format',
        'imperative': 'Imperative mood',
        'specificity': 'Specificity',
        'length': 'Length',
        'capitalisation': 'Capitalisation',
        'punctuation': 'Punctuation',
        'body': 'Has body',
    }
    WEIGHTS = {
        'conventional': 2, 'imperative': 2, 'specificity': 2,
        'length': 1, 'capitalisation': 1, 'punctuation': 1, 'body': 1,
    }

    for dim, label in DIM_LABELS.items():
        dim_score = dims.get(dim, 0)
        weight = WEIGHTS.get(dim, 1)
        bar_filled = round(dim_score / 10 * 10)
        bar = '█' * bar_filled + '░' * (10 - bar_filled)
        weight_str = f'×{weight}'
        color_dim = _score_color(dim_score * 10)
        t.add_row(label, f'[{color_dim}]{dim_score}/10[/{color_dim}]', f'{bar} {weight_str}')

    if scored['issues']:
        t.add_section()
        for issue in scored['issues']:
            t.add_row(f'  [yellow]⚠[/yellow] {issue}', '', '')

    header = (
        f'[bold]{commit.short_sha}[/bold]  '
        f'[{color}]{score}/100[/{color}]  '
        f'[{_grade_style(grade)}]Grade {grade}[/{_grade_style(grade)}]'
    )
    return Panel(t, title=header, border_style=color, box=box.ROUNDED)


def make_summary_panel(commits: list[Commit]) -> Panel:
    """Build a summary statistics panel for the batch."""
    if not commits:
        return Panel('[dim]No commits.[/dim]', title='Summary')

    scored_list = [score_commit(c) for c in commits]
    scores = [s['overall'] for s in scored_list]
    avg = round(sum(scores) / len(scores))
    grade_counts: dict[str, int] = {}
    for s in scored_list:
        grade_counts[s['grade']] = grade_counts.get(s['grade'], 0) + 1

    t = Table(box=box.SIMPLE, show_header=False, pad_edge=False)
    t.add_column('Metric', style='cyan')
    t.add_column('Value', justify='right', style='white')

    t.add_row('Commits analysed', str(len(commits)))
    t.add_row('Average score', f'[{_score_color(avg)}]{avg}/100[/{_score_color(avg)}]')
    t.add_row('Min / Max', f'{min(scores)} / {max(scores)}')
    t.add_row('Grade A', str(grade_counts.get('A', 0)))
    t.add_row('Grade B', str(grade_counts.get('B', 0)))
    t.add_row('Grade C', str(grade_counts.get('C', 0)))
    t.add_row('Grade D+F', str(grade_counts.get('D', 0) + grade_counts.get('F', 0)))

    # Most common issue
    all_issues: list[str] = []
    for s in scored_list:
        all_issues.extend(s['issues'])
    if all_issues:
        from collections import Counter
        top_issue = Counter(all_issues).most_common(1)[0][0]
        t.add_section()
        t.add_row('Top issue', top_issue[:40])

    return Panel(t, title='Batch Summary', border_style='cyan', box=box.ROUNDED)


def make_histogram(commits: list[Commit]) -> Panel:
    """Build a score distribution histogram."""
    if not commits:
        return Panel('[dim]No data.[/dim]', title='Score Distribution')

    scored_list = [score_commit(c) for c in commits]
    scores = [s['overall'] for s in scored_list]

    buckets = {'0-39': 0, '40-59': 0, '60-74': 0, '75-89': 0, '90-100': 0}
    for s in scores:
        if s < 40:
            buckets['0-39'] += 1
        elif s < 60:
            buckets['40-59'] += 1
        elif s < 75:
            buckets['60-74'] += 1
        elif s < 90:
            buckets['75-89'] += 1
        else:
            buckets['90-100'] += 1

    max_count = max(buckets.values()) or 1
    t = Table(box=box.SIMPLE, show_header=False, pad_edge=False)
    t.add_column('Range', style='dim', width=8)
    t.add_column('n', justify='right', width=4)
    t.add_column('', style='cyan')

    colors = {'0-39': 'red', '40-59': 'dark_orange', '60-74': 'yellow',
              '75-89': 'cyan', '90-100': 'green'}
    for label, count in buckets.items():
        bar_width = round(count / max_count * 20) if count else 0
        color = colors[label]
        bar = f'[{color}]{"█" * bar_width}[/{color}]'
        t.add_row(label, str(count), bar)

    return Panel(t, title='Score Distribution', border_style='dim', box=box.ROUNDED)
