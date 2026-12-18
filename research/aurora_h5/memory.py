"""Small local episodic memory baseline for AURORA-H5.

This is transparent lexical retrieval, not an embedding model or a claim of
human-like memory. Each record retains its source and timestamp.
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable


_WORDS = re.compile(r"[a-z0-9_'-]+", re.IGNORECASE)


def _terms(text: str) -> set[str]:
    return {word.lower() for word in _WORDS.findall(text) if len(word) > 1}


class EpisodicMemory:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.touch(exist_ok=True)

    def add(self, content: str, *, source: str, tags: Iterable[str] = ()) -> dict:
        if not content.strip():
            raise ValueError("Memory content cannot be empty")
        if not source.strip():
            raise ValueError("A provenance source is required")
        record = {
            "created_at": datetime.now(timezone.utc).isoformat(),
            "content": content.strip(),
            "source": source.strip(),
            "tags": sorted({str(tag).strip() for tag in tags if str(tag).strip()}),
        }
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
        return record

    def retrieve(self, query: str, *, limit: int = 5) -> list[dict]:
        if limit < 1:
            return []
        query_terms = _terms(query)
        if not query_terms:
            return []
        scored: list[tuple[float, int, dict]] = []
        with self.path.open("r", encoding="utf-8") as handle:
            for index, line in enumerate(handle):
                if not line.strip():
                    continue
                record = json.loads(line)
                haystack = record["content"] + " " + " ".join(record.get("tags", []))
                terms = _terms(haystack)
                overlap = len(query_terms & terms)
                if overlap:
                    score = overlap / max(1, len(query_terms))
                    scored.append((score, index, record))
        scored.sort(key=lambda item: (-item[0], -item[1]))
        return [
            {**record, "retrieval_score": score}
            for score, _, record in scored[:limit]
        ]
