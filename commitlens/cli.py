"""Command-line interface for commitlens."""
from __future__ import annotations
import argparse
import asyncio
import sys
from pathlib import Path
from rich.console import Console
from rich.layout import Layout
from rich.panel import Panel
from rich.text import Text
from rich import box

console = Console(stderr=True)


def _build_parser() -> argparse.ArgumentParser:
    from .config import load_config
    cfg = load_config()
    p = argparse.ArgumentParser(
        prog='commitlens',
        description='Async git commit message quality analyser with AI-powered feedback.',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
examples:
  commitlens .                         # analyse last 20 commits in current repo
  commitlens . -n 50                   # analyse last 50 commits
  commitlens . --detail abc1234        # detailed score + AI for one commit
  commitlens . --ai-summary            # AI pattern analysis of the full batch
  commitlens . --no-ai                 # heuristic scoring only, no API needed
  commitlens . --format json           # output scores as JSON
  commitlens . --format csv            # output scores as CSV
  commitlens . --authors               # show per-author quality leaderboard
  commitlens . --min-score 70 --fix    # show only bad commits and stream fixes

config (~/.commitlens.toml):
  limit      = 20
  branch     = "HEAD"
  format     = "table"
  no_ai      = false
  min_score  = 0
  model      = "claude-haiku-4-5-20251001"
""",
    )
    p.add_argument('repo', nargs='?', default='.', help='Path to git repo (default: .)')
    p.add_argument('-n', '--limit', type=int, default=cfg.limit, metavar='N',
                   help=f'Number of commits to analyse (default: {cfg.limit})')
    p.add_argument('--branch', default=cfg.branch, metavar='REF',
                   help=f'Branch / ref to analyse (default: {cfg.branch})')
    p.add_argument('--since', metavar='DATE',
                   help='Only commits after this date (e.g. "1 week ago", "2026-01-01")')
    p.add_argument('--author', metavar='NAME',
                   help='Filter commits by author name or email')
    p.add_argument('--detail', metavar='SHA',
                   help='Show full score breakdown + AI suggestion for a specific commit SHA')
    p.add_argument('--ai-summary', action='store_true',
                   help='Stream an AI pattern analysis of the full commit batch')
    p.add_argument('--fix', action='store_true',
                   help='For each low-scoring commit, stream an AI rewrite suggestion')
    p.add_argument('--min-score', type=int, default=cfg.min_score, metavar='N',
                   help=f'Only flag/fix commits with score below N (default: {cfg.min_score})')
    p.add_argument('--no-ai', action='store_true', default=cfg.no_ai,
                   help='Heuristic scoring only — skip all Anthropic API calls')
    p.add_argument('--authors', action='store_true',
                   help='Show per-author commit quality leaderboard')
    p.add_argument('--format', '-f', choices=['table', 'json', 'csv'], default=cfg.format,
                   help=f'Output format (default: {cfg.format})')
    p.add_argument('--version', action='version', version='commitlens 1.1.0')
    return p


async def _run(args: argparse.Namespace) -> int:
    from .git import get_commits, score_commit
    from .display import (
        make_commit_table, make_score_detail_panel, make_summary_panel,
        make_histogram, console as display_console,
    )

    repo = Path(args.repo).resolve()
    if not (repo / '.git').exists() and not (repo / '.git').is_file():
        console.print(f'[red]✗ Not a git repository: {repo}[/red]')
        return 2

    console.print(f'[dim]Analysing [bold]{repo}[/bold] ({args.limit} commits)…[/dim]')

    try:
        commits = await get_commits(
            repo_path=repo,
            limit=args.limit,
            branch=args.branch,
            since=args.since,
            author=args.author,
        )
    except RuntimeError as e:
        console.print(f'[red]✗ {e}[/red]')
        return 1

    if not commits:
        console.print('[dim]No commits found.[/dim]')
        return 0

    # --authors leaderboard
    if args.authors:
        from .authors import make_author_table, authors_to_json
        if args.format == 'json':
            print(authors_to_json(commits))
        else:
            display_console.print(make_author_table(commits))
        return 0

    # --detail mode: single commit deep-dive
    if args.detail:
        sha_prefix = args.detail.lower()
        match = next((c for c in commits if c.sha.startswith(sha_prefix) or c.short_sha == sha_prefix), None)
        if match is None:
            console.print(f'[red]Commit {args.detail!r} not found in the {args.limit} most recent commits.[/red]')
            return 1
        display_console.print(make_score_detail_panel(match))
        if not args.no_ai:
            scored = score_commit(match)
            display_console.print('\n[bold cyan]AI Analysis[/bold cyan]\n')
            try:
                from .ai import stream_analysis
                for chunk in stream_analysis(match.subject, match.body, scored):
                    print(chunk, end='', flush=True)
                print('\n')
            except EnvironmentError as e:
                display_console.print(f'\n[yellow]⚠ {e}[/yellow]')
        return 0

    # JSON / CSV output
    if args.format in ('json', 'csv'):
        from .formatter import to_json, to_csv
        if args.format == 'json':
            print(to_json(commits))
        else:
            print(to_csv(commits), end='')
        return 0

    # --- Live Rich dashboard ---
    scored_commits = [(c, score_commit(c)) for c in commits]
    if args.min_score > 0:
        scored_commits = [(c, s) for c, s in scored_commits if s['overall'] < args.min_score]
        if not scored_commits:
            console.print(f'[green]✓ All commits score ≥ {args.min_score}.[/green]')
            return 0

    display_console.print()
    display_console.print(make_commit_table([c for c, _ in scored_commits]))
    display_console.print()

    cols = Layout()
    cols.split_row(
        Layout(make_summary_panel([c for c, _ in scored_commits]), name='summary'),
        Layout(make_histogram([c for c, _ in scored_commits]), name='hist'),
    )
    display_console.print(cols)

    # --fix: stream AI rewrites for low-scoring commits
    if args.fix and not args.no_ai:
        from .ai import stream_analysis
        to_fix = [(c, s) for c, s in scored_commits if s['overall'] < max(args.min_score, 75)]
        if not to_fix:
            display_console.print('[green]✓ No commits below the fix threshold.[/green]')
        else:
            display_console.print(f'\n[bold cyan]AI Fix Suggestions ({len(to_fix)} commits)[/bold cyan]\n')
            for commit, scored in to_fix:
                display_console.print(
                    f'[bold]{commit.short_sha}[/bold] [{_score_label(scored["overall"])}]'
                    f' {commit.subject}'
                )
                try:
                    for chunk in stream_analysis(commit.subject, commit.body, scored):
                        print(chunk, end='', flush=True)
                    print('\n')
                except EnvironmentError as e:
                    display_console.print(f'[yellow]⚠ {e}[/yellow]')
                    break

    # --ai-summary: batch pattern analysis
    if args.ai_summary and not args.no_ai:
        from .ai import stream_batch_summary
        commits_text = '\n'.join(
            f'{c.short_sha}: {c.subject} [score={s["overall"]}]'
            for c, s in scored_commits
        )
        display_console.print('\n[bold cyan]AI Batch Analysis[/bold cyan]\n')
        try:
            for chunk in stream_batch_summary(commits_text, str(repo)):
                print(chunk, end='', flush=True)
            print('\n')
        except EnvironmentError as e:
            display_console.print(f'[yellow]⚠ {e}[/yellow]')

    return 0


def _score_label(score: int) -> str:
    color = ('green' if score >= 80 else 'yellow' if score >= 60
             else 'dark_orange' if score >= 40 else 'red')
    return f'[{color}]{score}/100[/{color}]'


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    return asyncio.run(_run(args))


def entry_point() -> None:
    sys.exit(main())
