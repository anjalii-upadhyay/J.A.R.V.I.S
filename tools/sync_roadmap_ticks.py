"""Copy the ticks from the owner's roadmap page into Jarvis's roadmap progress (D124).

The page ("My route to June 2027" on claude.ai) keeps its ticks in the artifact's database, which Jarvis cannot reach.
Claude Code reads that document ({"done": {block id: {...}}, "topics": {"dsa:0": true}}) and saves it as JSON; this
script records every ticked block as done (source "page") and every ticked topic as finished early.

Only ticks count: a block that is not ticked on the page and not marked done with Jarvis stays backlog. A block
unticked on the page that Jarvis had from the page before is cleared again; blocks marked done by voice or Calendar
are left alone.

    .venv\\Scripts\\python.exe tools\\sync_roadmap_ticks.py path\\to\\progress.json
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from jarvis.tools import roadmap  # noqa: E402


def sync(page: dict) -> dict:
    rm = roadmap.load()
    if rm is None:
        raise SystemExit("No roadmap data file (~/.jarvis/roadmap/roadmap.json).")
    done = page.get("done") or {}
    topics = {key for key, on in (page.get("topics") or {}).items() if on}
    prog = roadmap.progress()
    added = cleared = unknown = 0
    for block_id in done:
        block = rm.block(block_id)
        if block is None:
            unknown += 1
            continue
        if not prog.done(block_id):
            roadmap.record(block, "done", source="page")
            added += 1
    for block_id, row in prog.blocks.items():
        if row.get("source") == "page" and row["status"] == "done" and block_id not in done:
            roadmap.clear(block_id)
            cleared += 1
    for key in topics - prog.topics:
        roadmap.set_topic(key, True)
    roadmap.meta("page_synced", json.dumps({"blocks": len(done), "topics": sorted(topics)}))
    return {"ticked_on_page": len(done), "newly_done": added, "cleared": cleared, "unknown_ids": unknown,
            "topics": sorted(topics)}


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    print(json.dumps(sync(json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))), indent=1))
