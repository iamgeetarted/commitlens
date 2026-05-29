"""Persistent configuration for commitlens via ~/.commitlens.toml."""
from __future__ import annotations
import sys
from dataclasses import dataclass
from pathlib import Path

_CONFIG_PATH = Path.home() / ".commitlens.toml"


@dataclass
class Config:
    limit: int = 20
    branch: str = "HEAD"
    format: str = "table"
    no_ai: bool = False
    min_score: int = 0
    model: str = "claude-haiku-4-5-20251001"


def load_config(path: Path = _CONFIG_PATH) -> Config:
    """Load config from ~/.commitlens.toml, returning defaults if absent."""
    cfg = Config()
    if not path.exists():
        return cfg
    try:
        if sys.version_info >= (3, 11):
            import tomllib
            data = tomllib.loads(path.read_text(encoding="utf-8"))
        else:
            try:
                import tomli as tomllib  # type: ignore[import]
                data = tomllib.loads(path.read_bytes())
            except ImportError:
                return cfg
        cfg.limit = int(data.get("limit", cfg.limit))
        cfg.branch = str(data.get("branch", cfg.branch))
        cfg.format = str(data.get("format", cfg.format))
        cfg.no_ai = bool(data.get("no_ai", cfg.no_ai))
        cfg.min_score = int(data.get("min_score", cfg.min_score))
        cfg.model = str(data.get("model", cfg.model))
    except Exception:
        pass
    return cfg
