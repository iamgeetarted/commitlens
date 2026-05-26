"""AI-powered commit message analysis using the Anthropic streaming API."""

from __future__ import annotations

import os
from typing import Iterator


def _client():
    import anthropic
    api_key = os.environ.get('ANTHROPIC_API_KEY')
    if not api_key:
        raise EnvironmentError(
            'ANTHROPIC_API_KEY is not set. Export it or pass --no-ai to skip AI analysis.'
        )
    return anthropic.Anthropic(api_key=api_key)


def stream_analysis(subject: str, body: str, score_data: dict) -> Iterator[str]:
    """
    Stream a Claude AI analysis and improvement suggestion for a commit message.

    Yields text chunks as they arrive.
    """
    client = _client()
    issues_text = '\n'.join(f'- {i}' for i in score_data['issues']) or '- None detected'
    dimensions = score_data['dimensions']

    prompt = f"""You are a code review expert specialising in git commit message quality.

Commit message:
Subject: {subject!r}
{('Body: ' + body) if body else '(no body)'}

Quality score: {score_data['overall']}/100 (grade {score_data['grade']})
Dimension scores (0-10):
  Conventional format:  {dimensions.get('conventional', '?')}
  Imperative mood:      {dimensions.get('imperative', '?')}
  Specificity:          {dimensions.get('specificity', '?')}
  Length:               {dimensions.get('length', '?')}
  Capitalisation:       {dimensions.get('capitalisation', '?')}
  Punctuation:          {dimensions.get('punctuation', '?')}
  Has body:             {dimensions.get('body', '?')}

Issues found:
{issues_text}

Respond in this exact format:
**Assessment** (1-2 sentences): what works and what doesn't
**Rewrite**: a single improved subject line (max 72 chars, Conventional Commit format)
**Tip** (1 sentence): the single most important habit to improve commit quality

Be direct and concrete. No filler phrases."""

    with client.messages.stream(
        model='claude-haiku-4-5-20251001',
        max_tokens=300,
        messages=[{'role': 'user', 'content': prompt}],
    ) as stream:
        for text in stream.text_stream:
            yield text


def stream_batch_summary(commits_text: str, repo_path: str) -> Iterator[str]:
    """
    Stream a high-level summary of commit message patterns across a batch.

    *commits_text* is a pre-formatted block of "sha: subject" lines.
    """
    client = _client()

    prompt = f"""You are a code review expert. Analyse the overall commit message quality patterns
in this repository's recent history:

{commits_text}

Provide a concise report (5-7 sentences) covering:
1. The dominant commit style and its consistency
2. The most common quality issues across the batch
3. One specific, actionable recommendation to improve the team's commit hygiene

Be concrete — reference actual commit messages where relevant. Use markdown."""

    with client.messages.stream(
        model='claude-haiku-4-5-20251001',
        max_tokens=400,
        messages=[{'role': 'user', 'content': prompt}],
    ) as stream:
        for text in stream.text_stream:
            yield text
