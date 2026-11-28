#!/usr/bin/env python3
"""Count each task's real single-shot prompt, so the size strata rest on measurements.

Builds the prompt the way the single-shot solver does (same files, order and
instructions; legacybench.solvers.single_shot) from the clones in docker/repos/, and
counts it with Anthropic's token-counting endpoint (free; needs ANTHROPIC_API_KEY),
tiktoken o200k_base as an approximation for the OpenAI models, and Google's
countTokens when GOOGLE_API_KEY is set. With --write the counts go into the manifest
under size.prompt_tokens (docs/00 section 12, P1).

    python scripts/count_prompt_tokens.py tasks/pilot.yaml [--write]
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from legacybench.manifest import Manifest  # noqa: E402
from legacybench.solvers.single_shot import build_prompt, list_snapshot_paths, render_snapshot  # noqa: E402
from legacybench.tasks import _sample  # noqa: E402

CLAUDE = "claude-opus-5-5"
GEMINI = "gemini-4-argon"


def prompt_for(task, repos: Path) -> tuple[str, int]:
    repo = repos / task.image_dir.rsplit("/", 1)[-1]
    paths = list_snapshot_paths(repo)
    files = [(rel, (repo / rel).read_text(encoding="utf-8", errors="replace")) for rel in paths]
    snapshot, _ = render_snapshot(files)
    return build_prompt(_sample(task).metadata, snapshot), len(paths)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("manifest")
    ap.add_argument("--repos", type=Path, default=ROOT / "docker" / "repos")
    ap.add_argument("--write", action="store_true")
    args = ap.parse_args()

    import anthropic
    import tiktoken

    claude = anthropic.Anthropic()
    enc = tiktoken.get_encoding("o200k_base")
    gemini = None
    if os.environ.get("GOOGLE_API_KEY"):
        from google import genai

        gemini = genai.Client()

    m = Manifest.load(args.manifest)
    print(f"{'task':58} {'str':3} {'files':>5} {'LOCx10':>7} {'claude':>7} {'o200k':>7} {'gemini':>7} {'claude/LOCx10':>13}")
    for t in m.tasks:
        prompt, n_files = prompt_for(t, args.repos)
        counts = {
            f"anthropic/{CLAUDE}": claude.messages.count_tokens(model=CLAUDE, messages=[{"role": "user", "content": prompt}]).input_tokens,
            "tiktoken/o200k_base": len(enc.encode(prompt)),
        }
        if gemini is not None:
            counts[f"google/{GEMINI}"] = gemini.models.count_tokens(model=GEMINI, contents=prompt).total_tokens
        t.size.prompt_tokens = counts
        c = counts[f"anthropic/{CLAUDE}"]
        print(
            f"{t.id:58} {t.stratum.value:3} {n_files:5d} {t.size.est_output_tokens:7d} {c:7d} "
            f"{counts['tiktoken/o200k_base']:7d} {counts.get(f'google/{GEMINI}', 0) or '-':>7} {c / max(t.size.est_output_tokens, 1):13.2f}"
        )
    if args.write:
        m.dump(args.manifest)
        print(f"wrote size.prompt_tokens for {len(m.tasks)} tasks to {args.manifest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
