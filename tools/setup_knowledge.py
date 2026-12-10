r"""Download EmbeddingGemma 2 (text part) for the knowledge base (Roadmap 3.19, D155).

    .venv\Scripts\python.exe tools\setup_knowledge.py            # q8: about 350 MB, nearly full precision
    .venv\Scripts\python.exe tools\setup_knowledge.py --dtype q4  # about 210 MB, a little less exact
    .venv\Scripts\python.exe tools\setup_knowledge.py --check     # only say whether it is installed

Run it while the laptop is plugged in. Jarvis never downloads the model by itself.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from jarvis.tools import knowledge_embed  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dtype", choices=sorted(knowledge_embed.DTYPES), default=knowledge_embed.DEFAULT_DTYPE)
    parser.add_argument("--check", action="store_true", help="only report whether the model is installed")
    args = parser.parse_args()
    if args.check:
        installed = knowledge_embed.is_installed(args.dtype)
        print(f"EmbeddingGemma 2 ({args.dtype}) is {'installed' if installed else 'NOT installed'} in {knowledge_embed.model_dir()}")
        return 0 if installed else 1
    knowledge_embed.download(args.dtype)
    print(f"Done: {knowledge_embed.model_dir()}")
    print(f"Set JARVIS_EMBED_DTYPE={args.dtype} in .env if it is not q8, then ask Jarvis to update the knowledge base.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
