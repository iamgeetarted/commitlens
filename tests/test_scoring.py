"""Tests for commit message scoring logic."""

import pytest
from datetime import datetime

from commitlens.git import Commit, score_commit


def _make_commit(subject: str, body: str = '', insertions: int = 0, deletions: int = 0) -> Commit:
    return Commit(
        sha='abc1234567890',
        short_sha='abc1234',
        author='Test Author',
        date=datetime.now(),
        subject=subject,
        body=body,
        insertions=insertions,
        deletions=deletions,
    )


class TestConventionalFormat:
    def test_valid_conventional_scores_high(self):
        commit = _make_commit('feat(auth): add PKCE flow support')
        result = score_commit(commit)
        assert result['dimensions']['conventional'] == 10

    def test_fix_prefix_scores_high(self):
        commit = _make_commit('fix: correct null pointer in login handler')
        result = score_commit(commit)
        assert result['dimensions']['conventional'] == 10

    def test_no_prefix_scores_zero(self):
        commit = _make_commit('added some stuff')
        result = score_commit(commit)
        assert result['dimensions']['conventional'] == 0

    def test_breaking_change_marker(self):
        commit = _make_commit('feat!: remove deprecated API endpoints')
        result = score_commit(commit)
        assert result['dimensions']['conventional'] == 10


class TestImperativeMood:
    def test_imperative_starter_scores_high(self):
        commit = _make_commit('feat: add dark mode toggle')
        result = score_commit(commit)
        assert result['dimensions']['imperative'] == 10

    def test_past_tense_scores_low(self):
        commit = _make_commit('Added dark mode toggle')
        result = score_commit(commit)
        assert result['dimensions']['imperative'] == 2
        assert any('imperative' in issue.lower() for issue in result['issues'])

    def test_fix_verb_imperative(self):
        commit = _make_commit('fix: resolve race condition in scheduler')
        result = score_commit(commit)
        assert result['dimensions']['imperative'] == 10


class TestLength:
    def test_ideal_length_scores_max(self):
        # 20-50 chars
        commit = _make_commit('feat: add OAuth2 login flow')  # 27 chars
        result = score_commit(commit)
        assert result['dimensions']['length'] == 10

    def test_too_short_penalised(self):
        commit = _make_commit('fix bug')
        result = score_commit(commit)
        assert result['dimensions']['length'] <= 2

    def test_too_long_penalised(self):
        long_subject = 'fix: ' + 'a' * 80
        commit = _make_commit(long_subject)
        result = score_commit(commit)
        assert result['dimensions']['length'] <= 4


class TestSpecificity:
    def test_generic_wip_scores_zero(self):
        commit = _make_commit('wip')
        result = score_commit(commit)
        assert result['dimensions']['specificity'] == 0

    def test_specific_message_scores_high(self):
        commit = _make_commit('feat: implement exponential backoff for retry logic')
        result = score_commit(commit)
        assert result['dimensions']['specificity'] == 10


class TestOverallScore:
    def test_perfect_commit_scores_high(self):
        commit = _make_commit(
            'feat(api): add rate limiting middleware with Redis backend',
            body='Implements token bucket algorithm to prevent API abuse.\n\nCloses #123',
        )
        result = score_commit(commit)
        assert result['overall'] >= 75
        assert result['grade'] in ('A', 'B')

    def test_terrible_commit_scores_low(self):
        commit = _make_commit('wip')
        result = score_commit(commit)
        assert result['overall'] < 40
        assert result['grade'] in ('D', 'F')

    def test_grade_boundaries(self):
        good = _make_commit('feat: implement dark mode with system preference detection')
        result = score_commit(good)
        assert result['grade'] in ('A', 'B', 'C')

    def test_large_diff_without_body_flagged(self):
        commit = _make_commit('fix: patch memory leak', insertions=200, deletions=150)
        result = score_commit(commit)
        assert result['dimensions']['body'] <= 3
        assert any('body' in issue.lower() or 'large' in issue.lower() for issue in result['issues'])

    def test_trailing_period_penalised(self):
        commit = _make_commit('feat: add new feature.')
        result = score_commit(commit)
        assert result['dimensions']['punctuation'] == 2
