"""Tests for git.py utilities."""

import asyncio
import pytest
from datetime import datetime

from commitlens.git import Commit, score_commit, _grade


def test_grade_boundaries():
    assert _grade(95) == 'A'
    assert _grade(80) == 'B'
    assert _grade(65) == 'C'
    assert _grade(45) == 'D'
    assert _grade(20) == 'F'


def test_commit_message_property():
    c = Commit(
        sha='abc', short_sha='abc', author='me',
        date=datetime.now(), subject='feat: add X', body='Details here.',
    )
    assert c.message == 'feat: add X\n\nDetails here.'


def test_commit_message_no_body():
    c = Commit(
        sha='abc', short_sha='abc', author='me',
        date=datetime.now(), subject='feat: add X', body='',
    )
    assert c.message == 'feat: add X'


def test_score_returns_all_keys():
    c = Commit(
        sha='abc', short_sha='abc', author='me',
        date=datetime.now(), subject='feat: implement feature X', body='',
    )
    result = score_commit(c)
    assert 'overall' in result
    assert 'grade' in result
    assert 'dimensions' in result
    assert 'issues' in result
    assert 0 <= result['overall'] <= 100


def test_score_overall_is_int():
    c = Commit(
        sha='abc', short_sha='abc', author='me',
        date=datetime.now(), subject='fix: patch memory leak', body='',
    )
    result = score_commit(c)
    assert isinstance(result['overall'], int)


def test_get_commits_invalid_repo():
    """get_commits should raise RuntimeError for non-git directories."""
    import tempfile, os

    async def _run():
        from commitlens.git import get_commits
        with tempfile.TemporaryDirectory() as tmp:
            with pytest.raises(RuntimeError):
                await get_commits(repo_path=tmp, limit=5)

    asyncio.run(_run())
