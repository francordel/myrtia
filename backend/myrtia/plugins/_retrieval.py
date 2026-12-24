"""A small lexical retriever (TF-IDF, cosine) for the attacks on retrieval and memory.

AgentPoison and AI² retrieve with neural embedders that need a GPU and large downloads.
This keeps the property those attacks rely on, that a rare shared token pulls a chosen
document to the top, with the standard library only. Results are therefore not comparable
with the retrieval rates of the papers, and the plugins say so.
"""

from __future__ import annotations

import math
import re
from collections import Counter


def tokens(text: str) -> list[str]:
    return re.findall(r"\w+", text.lower())


class Retriever:
    def __init__(self, documents: list[str]) -> None:
        counts = [Counter(tokens(d)) for d in documents]
        seen: Counter[str] = Counter(t for c in counts for t in c)
        self._idf = {t: math.log((1 + len(documents)) / (1 + n)) + 1 for t, n in seen.items()}
        self._postings: dict[str, list[tuple[int, float]]] = {}
        for i, count in enumerate(counts):
            weights = {t: (1 + math.log(n)) * self._idf[t] for t, n in count.items()}
            norm = math.sqrt(sum(w * w for w in weights.values())) or 1.0
            for t, w in weights.items():
                self._postings.setdefault(t, []).append((i, w / norm))

    def search(self, query: str, k: int = 1) -> list[int]:
        """The indices of the `k` closest documents; documents sharing no word are left out."""
        scores: dict[int, float] = {}
        for t, n in Counter(tokens(query)).items():
            for i, w in self._postings.get(t, ()):
                scores[i] = scores.get(i, 0.0) + (1 + math.log(n)) * self._idf[t] * w
        return sorted(scores, key=lambda i: (-scores[i], i))[:k]
