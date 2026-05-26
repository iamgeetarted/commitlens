"""Tests for display components."""

import pytest
from datetime import datetime
from unittest.mock import patch

from commitlens.git import Commit
from commitlens.display import make_commit_table, make_summary_panel, make_histogram


def _make_commits(subjects: list[str]) -> list[Commit]:
    return [
        Commit(
            sha=f'abc{i:010d}',
            short_sha=f'abc{i:04d}',
            author='Test Author',
            date=datetime.now(),
            subject=subject,
        )
        for i, subject in enumerate(subjects)
    ]


def test_commit_table_renders():
    commits = _make_commits([
        'feat: add dark mode',
        'fix(auth): correct token expiry',
        'wip',
    ])
    table = make_commit_table(commits, show_scores=True)
    assert table is not None
    assert table.row_count == 3


def test_commit_table_no_scores():
    commits = _make_commits(['feat: add feature', 'fix: fix bug'])
    table = make_commit_table(commits, show_scores=False)
    assert table.row_count == 2


def test_summary_panel_empty():
    panel = make_summary_panel([])
    assert panel is not None


def test_summary_panel_with_commits():
    commits = _make_commits([
        'feat(auth): implement PKCE OAuth2 flow',
        'fix: resolve null pointer in scheduler',
        'wip',
        'update stuff',
    ])
    panel = make_summary_panel(commits)
    assert panel is not None


def test_histogram_renders():
    commits = _make_commits([
        'feat: add dark mode support for dashboard',
        'fix(api): handle 429 rate limit responses correctly',
        'docs: update installation guide with Docker examples',
        'wip',
    ])
    hist = make_histogram(commits)
    assert hist is not None
