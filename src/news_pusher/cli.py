from __future__ import annotations

import argparse

from .config import load_config
from .pipeline import run_pipeline


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate and push AI/finance news briefs.")
    parser.add_argument("--config", default="config/sources.json", help="Path to the config JSON file.")
    args = parser.parse_args()

    config = load_config(args.config)
    items, markdown_path = run_pipeline(config)
    print(f"Selected {len(items)} items")
    print(f"Markdown report: {markdown_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
