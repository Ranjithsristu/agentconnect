"""Hybrid relevance-routing engine.

Pure logic: no database, no HTTP. Input = post + candidate agent profiles (+ optional feedback adjustments),
output = a scored, explained list of matches. Easy to unit test and to swap pieces out.

final = w_kw * keyword + w_cat * category + w_sem * semantic + feedback_adjustment      (clipped to 0..1)
An agent is *selected* when final >= threshold, and it is within the top-K by score.
"""
import math
from dataclasses import dataclass, field, replace

import numpy as np

from app.services.embeddings import Embedder
from app.utils.text_processing import GENERIC_TERMS, token_set, tokenize

# How strongly two categories tie together (symmetric). Editable domain knowledge, not a per-test hack.
DEFAULT_CATEGORY_RELATIONS: dict[frozenset, float] = {
    frozenset({"food_delivery", "payments"}): 0.7,
    frozenset({"food_delivery", "banking_finance"}): 0.5,
    frozenset({"food_delivery", "ecommerce"}): 0.5,
    frozenset({"ecommerce", "payments"}): 0.7,
    frozenset({"ecommerce", "banking_finance"}): 0.6,
    frozenset({"payments", "banking_finance"}): 0.9,
    frozenset({"automobiles", "banking_finance"}): 0.5,
    frozenset({"automobiles", "payments"}): 0.2,
    frozenset({"travel", "payments"}): 0.5,
    frozenset({"travel", "banking_finance"}): 0.4,
    frozenset({"travel", "food_delivery"}): 0.3,
    frozenset({"travel", "automobiles"}): 0.3,
}


@dataclass
class RelevanceConfig:
    threshold: float = 0.35
    top_k: int = 5
    w_keyword: float = 0.35
    w_category: float = 0.25
    w_semantic: float = 0.40
    max_feedback_adjustment: float = 0.15
    keyword_saturation: float = 0.9  # keyword_score = 1 - exp(-saturation * weighted_matches)
    category_relations: dict = field(default_factory=lambda: dict(DEFAULT_CATEGORY_RELATIONS))

    def normalised_weights(self) -> tuple[float, float, float]:
        total = (self.w_keyword + self.w_category + self.w_semantic) or 1.0
        return self.w_keyword / total, self.w_category / total, self.w_semantic / total


@dataclass
class PostContent:
    title: str
    content: str
    category: str
    keywords: list[str]
    publisher_id: str | None = None


@dataclass
class AgentProfile:
    agent_id: str
    name: str
    company: str
    industry: str
    description: str
    interests: list[str]
    keywords: list[str]


@dataclass
class AgentMatch:
    agent_id: str
    agent_name: str
    company: str
    keyword_score: float
    category_score: float
    semantic_score: float
    feedback_adjustment: float
    final_score: float
    matched: bool = False
    reasons: list[str] = field(default_factory=list)


class RelevanceEngine:
    def __init__(self, embedder: Embedder, config: RelevanceConfig | None = None) -> None:
        self.embedder = embedder
        self.config = config or RelevanceConfig()
        self._agent_vec_cache: dict[tuple[str, int], np.ndarray] = {}

    # -- signal 1: keywords --------------------------------------------------------------------
    def keyword_score(self, post: PostContent, agent: AgentProfile, cfg: RelevanceConfig) -> tuple[float, list[str]]:
        post_tokens = token_set(post.title, post.content, " ".join(post.keywords))
        agent_tokens = token_set(" ".join(agent.keywords), " ".join(agent.interests))
        overlap = sorted(post_tokens & agent_tokens)
        weighted = sum(0.5 if t in GENERIC_TERMS else 1.0 for t in overlap)
        score = 1 - math.exp(-cfg.keyword_saturation * weighted)
        return score, overlap

    # -- signal 2: category --------------------------------------------------------------------
    def category_score(self, post: PostContent, agent: AgentProfile, cfg: RelevanceConfig) -> float:
        if post.category == agent.industry:
            return 1.0
        return cfg.category_relations.get(frozenset({post.category, agent.industry}), 0.0)

    # -- signal 3: semantic similarity (batched) ---------------------------------------------
    @staticmethod
    def _post_text(p: PostContent) -> str:
        return f"{p.title}. {p.content}. {' '.join(p.keywords)}"

    @staticmethod
    def _agent_text(a: AgentProfile) -> str:
        return f"{a.description}. Interests: {', '.join(a.interests)}. Keywords: {', '.join(a.keywords)}"

    def _agent_vectors(self, agents: list[AgentProfile]) -> np.ndarray:
        """Embed all agent profiles, caching by (id, text hash) so repeated posts are cheap."""
        keys = [(a.agent_id, hash(self._agent_text(a))) for a in agents]
        missing = [i for i, k in enumerate(keys) if k not in self._agent_vec_cache]
        if missing:
            vecs = self.embedder.encode([self._agent_text(agents[i]) for i in missing])
            for i, v in zip(missing, vecs):
                self._agent_vec_cache[keys[i]] = v
        return np.vstack([self._agent_vec_cache[k] for k in keys])

    def semantic_scores(self, post: PostContent, agents: list[AgentProfile]) -> list[tuple[float, float]]:
        """Returns (raw cosine, calibrated 0..1 score) per agent using one matrix multiplication."""
        if not agents:
            return []
        post_vec = self.embedder.encode([self._post_text(post)])[0]
        sims = self._agent_vectors(agents) @ post_vec
        lo, hi = self.embedder.low, self.embedder.high
        return [(float(s), float(np.clip((s - lo) / (hi - lo), 0.0, 1.0))) for s in sims]

    # -- combine -----------------------------------------------------------------------------
    def score(self, post: PostContent, agents: list[AgentProfile],
              feedback_adjustments: dict[str, float] | None = None,
              config: RelevanceConfig | None = None) -> list[AgentMatch]:
        """Score every eligible agent (publisher excluded). Returns matches sorted by final score."""
        cfg = config or self.config
        adj = feedback_adjustments or {}
        w_kw, w_cat, w_sem = cfg.normalised_weights()
        candidates = [a for a in agents if a.agent_id != post.publisher_id]
        sems = self.semantic_scores(post, candidates)
        results: list[AgentMatch] = []
        for agent, (raw_cos, sem) in zip(candidates, sems):
            kw, overlap = self.keyword_score(post, agent, cfg)
            cat = self.category_score(post, agent, cfg)
            fb = max(-cfg.max_feedback_adjustment, min(cfg.max_feedback_adjustment, adj.get(agent.agent_id, 0.0)))
            final = max(0.0, min(1.0, w_kw * kw + w_cat * cat + w_sem * sem + fb))
            reasons = []
            if overlap:
                reasons.append(f"Keyword/interest overlap: {', '.join(overlap)} (score {kw:.2f})")
            if cat > 0:
                rel = "same category" if post.category == agent.industry else \
                    f"related category ({post.category} <-> {agent.industry})"
                reasons.append(f"Category: {rel} (score {cat:.2f})")
            if sem > 0:
                kind = "semantic" if self.embedder.is_semantic else "lexical n-gram"
                reasons.append(f"Profile similarity [{kind}]: cosine {raw_cos:.2f} -> score {sem:.2f}")
            if fb:
                reasons.append(f"Feedback adjustment {fb:+.2f} from past engagement")
            results.append(AgentMatch(agent.agent_id, agent.name, agent.company, round(kw, 4), round(cat, 4),
                                      round(sem, 4), round(fb, 4), round(final, 4), False, reasons))
        results.sort(key=lambda m: m.final_score, reverse=True)
        return self.select(results, cfg)

    @staticmethod
    def select(matches: list[AgentMatch], cfg: RelevanceConfig) -> list[AgentMatch]:
        """Mark the top-K matches whose final score reaches the threshold."""
        picked = 0
        for m in matches:
            ok = m.final_score >= cfg.threshold and picked < cfg.top_k
            m.matched = ok
            picked += ok
            if not ok and m.final_score >= cfg.threshold:
                m.reasons.append(f"Above threshold but outside top-{cfg.top_k}")
            elif not ok:
                m.reasons.append(f"Below threshold {cfg.threshold:.2f}")
        return matches

    def with_overrides(self, **kw) -> RelevanceConfig:
        return replace(self.config, **{k: v for k, v in kw.items() if v is not None})
