from __future__ import annotations

import logging
from typing import Optional
from loguru import logger


class BM25Retriever:
    def __init__(self):
        self._corpus: list[str] = []
        self._doc_ids: list[int] = []
        self._tokenized_corpus: list[list[str]] = []
        self._avg_dl: float = 0
        self._df: dict[str, int] = {}
        self._tf: list[dict[str, int]] = []
        self._N: int = 0
        self._k1: float = 1.5
        self._b: float = 0.75

    def _tokenize(self, text: str) -> list[str]:
        try:
            import jieba
            return list(jieba.cut(text))
        except ImportError:
            return text.split()

    def index(self, doc_ids: list[int], documents: list[str]):
        self._corpus = documents
        self._doc_ids = doc_ids
        self._tokenized_corpus = [self._tokenize(doc) for doc in documents]
        self._N = len(documents)
        self._avg_dl = sum(len(tokens) for tokens in self._tokenized_corpus) / max(self._N, 1)

        self._df = {}
        self._tf = []
        for tokens in self._tokenized_corpus:
            tf: dict[str, int] = {}
            for token in tokens:
                tf[token] = tf.get(token, 0) + 1
            self._tf.append(tf)
            for token in set(tokens):
                self._df[token] = self._df.get(token, 0) + 1

    def search(self, query: str, top_k: int = 10) -> list[tuple[int, float]]:
        if not self._tokenized_corpus:
            return []

        query_tokens = self._tokenize(query)
        scores: list[tuple[int, float]] = []

        for i in range(self._N):
            score = 0.0
            dl = len(self._tokenized_corpus[i])
            for qt in query_tokens:
                if qt not in self._df:
                    continue
                idf = math_log((self._N - self._df[qt] + 0.5) / (self._df[qt] + 0.5) + 1)
                tf = self._tf[i].get(qt, 0)
                numerator = tf * (self._k1 + 1)
                denominator = tf + self._k1 * (1 - self._b + self._b * dl / max(self._avg_dl, 1e-9))
                score += idf * numerator / denominator
            if score > 0:
                scores.append((self._doc_ids[i], score))

        scores.sort(key=lambda x: -x[1])
        return scores[:top_k]


def math_log(x: float) -> float:
    import math
    return math.log(x) if x > 0 else 0


def reciprocal_rank_fusion(
    vector_results: list[tuple[int, float]],
    bm25_results: list[tuple[int, float]],
    k: int = 60,
    vector_weight: float = 1.0,
    bm25_weight: float = 1.0,
) -> list[tuple[int, float]]:
    scores: dict[int, float] = {}

    for rank, (doc_id, _) in enumerate(vector_results):
        scores[doc_id] = scores.get(doc_id, 0) + vector_weight / (k + rank + 1)

    for rank, (doc_id, _) in enumerate(bm25_results):
        scores[doc_id] = scores.get(doc_id, 0) + bm25_weight / (k + rank + 1)

    sorted_results = sorted(scores.items(), key=lambda x: -x[1])
    return sorted_results


class HybridRetriever:
    def __init__(self, vector_search_fn=None, bm25: Optional[BM25Retriever] = None):
        self._vector_search = vector_search_fn
        self._bm25 = bm25 or BM25Retriever()
        self._use_bm25 = True

    def search(
        self,
        query: str,
        top_k: int = 5,
        vector_top_k: int = 20,
        bm25_top_k: int = 20,
        vector_weight: float = 1.0,
        bm25_weight: float = 1.0,
    ) -> list[tuple[int, float]]:
        vector_results: list[tuple[int, float]] = []
        bm25_results: list[tuple[int, float]] = []

        if self._vector_search:
            try:
                raw = self._vector_search(query, top_k=vector_top_k)
                vector_results = [(int(r.get("doc_id", r.get("id", 0))), r.get("score", 0)) for r in raw]
            except Exception as e:
                logger.warning(f"[HybridRetriever] Vector search failed: {e}")

        if self._use_bm25:
            try:
                bm25_results = self._bm25.search(query, top_k=bm25_top_k)
            except Exception as e:
                logger.warning(f"[HybridRetriever] BM25 search failed: {e}")

        if not vector_results and not bm25_results:
            return []

        if not vector_results:
            return bm25_results[:top_k]

        if not bm25_results:
            return vector_results[:top_k]

        fused = reciprocal_rank_fusion(vector_results, bm25_results, vector_weight=vector_weight, bm25_weight=bm25_weight)
        return fused[:top_k]
