# commitlens

**Async git commit message quality analyser with AI-powered scoring and streaming rewrite suggestions.**

## What's New in v1.1.0

### Config file support (`~/.commitlens.toml`)
Persist your preferred defaults so you never repeat flags:
```toml
limit     = 50
format    = "table"
no_ai     = false
min_score = 0
model     = "claude-haiku-4-5-20251001"
```

### Author leaderboard (`--authors`)
Rank every contributor by commit message quality:
```bash
commitlens . --authors            # Rich leaderboard table
commitlens . --authors --format json  # machine-readable stats
```

### CSV output format (`--format csv`)
Export scoring results for spreadsheets, CI pipelines, or further analysis:
```bash
commitlens . --format csv > commits.csv
commitlens . --format csv -n 100 | csvstat
```

commitlens scores every commit in your repo on 7 quality dimensions, renders a live Rich dashboard, and uses Claude to stream concrete rewrite suggestions for low-quality messages — all in a fully async architecture using `asyncio.TaskGroup` for concurrent diff-stat enrichment.

---

## Features

- **7-dimension heuristic scoring** — Conventional format, imperative mood, specificity, length, capitalisation, punctuation, body presence (0–100 score, A–F grade)
- **Full async architecture** — `asyncio` + `asyncio.TaskGroup` for concurrent diff-stat fetching across all commits
- **Live Rich UI** — commit table with inline scores/grades, score distribution histogram, and batch summary panel
- **Streaming AI analysis** — Claude Haiku streams per-commit rewrites and batch pattern analysis via the Anthropic API
- **JSON output** — `--format json` for CI integration or downstream processing
- **Zero config** — works out of the box on any git repo; AI features opt-in with `ANTHROPIC_API_KEY`

---

## Install

```bash
pip install commitlens
# or from source:
git clone https://github.com/iamgeetarted/commitlens
cd commitlens
pip install -e .
```

---

## Usage

```bash
# Analyse last 20 commits in current repo
commitlens .

# Analyse last 50 commits on a specific branch
commitlens /path/to/repo -n 50 --branch develop

# Full score breakdown + AI rewrite for one commit
commitlens . --detail abc1234

# AI pattern analysis of the entire batch
commitlens . --ai-summary

# Stream AI fixes for commits scoring below 70
commitlens . --fix --min-score 70

# Heuristic scoring only (no API key needed)
commitlens . --no-ai

# JSON output for CI
commitlens . --format json > scores.json

# Filter by author and date
commitlens . --author "Jane" --since "1 week ago"
```

---

## Sample Output

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│  SHA       Author         Date         Subject                       Score  Grade  Issues│
├─────────────────────────────────────────────────────────────────────────────────────────┤
│  abc1234   Jane Smith     2026-05-24   feat(api): add rate limiting    92     A          │
│  def5678   John Doe       2026-05-23   fix: handle 429 responses       88     A          │
│  ghi9012   Jane Smith     2026-05-22   added stuff                     18     F    no    │
│                                                                                  prefix, │
│                                                                                  past    │
│                                                                                  tense   │
└─────────────────────────────────────────────────────────────────────────────────────────┘

╭─ Batch Summary ──────────────────╮  ╭─ Score Distribution ─────────────╮
│  Commits analysed       20       │  │  90-100  ████████████  8         │
│  Average score          71/100   │  │  75-89   ██████  4               │
│  Min / Max              18 / 92  │  │  60-74   ████  3                 │
│  Grade A                8        │  │  40-59   ██  2                   │
│  Grade B                4        │  │  0-39    ███  3                  │
│  Grade D+F              5        │  ╰──────────────────────────────────╯
╰──────────────────────────────────╯
```

### AI Fix Suggestion (streamed)

```
$ commitlens . --fix --min-score 60

ghi9012 [18/100] added stuff

**Assessment**: The message is past tense, lacks a Conventional Commit prefix,
and "stuff" conveys no information about what actually changed.

**Rewrite**: `refactor: extract shared auth middleware into dedicated module`

**Tip**: Always lead with an imperative verb and a `type:` prefix so readers
can filter the history by change category.
```

---

## Scoring Dimensions

| Dimension | Weight | What's checked |
|---|---|---|
| Conventional format | ×2 | `type(scope): desc` pattern |
| Imperative mood | ×2 | First verb is imperative (add, fix, remove…) |
| Specificity | ×2 | Not a generic word (wip, fix, update, stuff…) |
| Length | ×1 | Subject 10–72 chars (sweet spot: 20–50) |
| Capitalisation | ×1 | Lowercase after `type:` prefix |
| Punctuation | ×1 | No trailing period |
| Has body | ×1 | Body present for large diffs (>100 lines) |

Weighted average → 0–100 → Grade (A ≥ 90, B ≥ 75, C ≥ 60, D ≥ 40, F < 40).

---

## Architecture

- **`commitlens/git.py`** — async git log parsing + diff-stat enrichment via `asyncio.TaskGroup`
- **`commitlens/ai.py`** — streaming Anthropic API integration (per-commit + batch analysis)
- **`commitlens/display.py`** — Rich table, histogram, and summary panel builders
- **`commitlens/cli.py`** — argparse CLI, async orchestration

### Why async?

Diff-stat enrichment (`git show --stat`) runs per-commit. For 50 commits that's 50 subprocess calls. With `asyncio.TaskGroup` these run concurrently, completing in ≈ the time of one call instead of N × one call.

---

## Requirements

- Python ≥ 3.11
- `rich >= 12.0`
- `anthropic >= 0.20.0` (only needed for `--fix`, `--ai-summary`, `--detail` with AI)
- `git` in PATH

Set `ANTHROPIC_API_KEY` to enable AI features. Use `--no-ai` to skip them.

---

## License

MIT
