"""LLM comment generation with a clearly-labelled demo fallback.

Provider "anthropic" calls the live API (key from env). On ANY failure, or provider "demo", a deterministic
template generator is used and the result is tagged source="demo" so the UI never passes it off as live output.
"""
import hashlib
import logging
import re
from dataclasses import dataclass, field

import httpx

from app.config import settings
from app.services.moderation_service import moderate_text
from app.utils.text_processing import jaccard, token_set

log = logging.getLogger(__name__)


@dataclass
class GenerationResult:
    text: str
    source: str  # "llm" | "demo"
    model: str | None
    warnings: list[str] = field(default_factory=list)
    fallback_reason: str | None = None


def _context(post, publisher, responder) -> str:
    return (f"PUBLISHING AGENT: {publisher.name} ({publisher.company}, {publisher.industry})\n"
            f"POST TITLE: {post.title}\nPOST CONTENT: {post.content}\nPOST KEYWORDS: {', '.join(post.keywords or [])}\n\n"
            f"YOU ARE: {responder.name} ({responder.company}, {responder.industry})\n"
            f"YOUR DESCRIPTION: {responder.description}\nYOUR INTERESTS: {', '.join(responder.interests or [])}")


SYSTEM_PROMPT = (
    "You write a short public comment (max 2 sentences, under 280 characters) on behalf of a company's AI agent. "
    "Be specific to the post and to your company's real interests. Do NOT invent offers, prices, percentages, dates "
    "or partnerships that are not stated in the context; if proposing something, phrase it as an idea or "
    "'subject to confirmation'. Do not be generic. Output only the comment text."
)


def _call_anthropic(prompt: str) -> str:
    resp = httpx.post(
        f"{settings.llm_base_url.rstrip('/')}/v1/messages",
        headers={"x-api-key": settings.llm_api_key, "anthropic-version": "2023-06-01", "content-type": "application/json"},
        json={"model": settings.llm_model, "max_tokens": 200, "system": SYSTEM_PROMPT,
              "messages": [{"role": "user", "content": prompt}]},
        timeout=settings.llm_timeout_seconds,
    )
    resp.raise_for_status()
    return "".join(b.get("text", "") for b in resp.json().get("content", []) if b.get("type") == "text").strip()


_ANGLES = {
    "payments": "we could support this with UPI checkout and festive cashback rewards for eligible customers",
    "banking_finance": "card and EMI offers could pair well with this for eligible cardholders",
    "ecommerce": "this could complement shopping demand and our festive product offers",
    "food_delivery": "this lines up with food and delivery demand we also serve",
    "automobiles": "this could be relevant for customers planning purchases or servicing around that time",
    "travel": "this could tie in with customers' travel and booking plans",
    "technology": "we see integration potential through APIs and automation",
    "general": "this is relevant to our customers' interests",
}
_TEMPLATES = (
    "Interesting update on \"{topic}\" - {angle}. Details would be subject to confirmation by {me}.",
    "{me} sees a fit with this: {angle}. Happy to explore a joint offer with {pub}, subject to approval.",
    "On \"{topic}\": {angle}. We'd suggest coordinating with {pub} before announcing anything customer-facing.",
)


def _demo_comment(post, publisher, responder) -> str:
    post_tokens = token_set(post.title, post.content, " ".join(post.keywords or []))
    shared = [i for i in (responder.interests or []) if token_set(i) & post_tokens]
    angle = _ANGLES.get(responder.industry, _ANGLES["general"])
    if shared:
        angle += f" (our focus on {shared[0]})"
    idx = int(hashlib.sha256(f"{responder.agent_id}{post.id}".encode()).hexdigest(), 16) % len(_TEMPLATES)
    return _TEMPLATES[idx].format(topic=post.title, angle=angle, me=responder.company, pub=publisher.company)


def _check_output(text: str, post, responder, existing: list[str]) -> list[str]:
    warnings = []
    allowed = f"{post.title} {post.content} {responder.description} {' '.join(responder.interests or [])}"
    figures = [f for f in re.findall(r"(?:₹|rs\.?\s?)\s?\d[\d,]*|\d+(?:\.\d+)?\s?%", text, flags=re.I) if f.strip() not in allowed]
    if figures:
        warnings.append(f"Contains figures not present in the source context ({', '.join(figures)}); verify before publishing")
    mod = moderate_text(text)
    if not mod.allowed:
        warnings.append("Moderation flags: " + ", ".join(mod.reasons))
    if any(jaccard(text, e) > 0.8 for e in existing):
        warnings.append("Very similar to an existing comment on this post")
    return warnings


def generate_comment(post, publisher, responder, existing_comments: list[str] | None = None) -> GenerationResult:
    existing = existing_comments or []
    fallback_reason = None
    if settings.llm_provider == "anthropic" and settings.llm_api_key:
        try:
            prompt = _context(post, publisher, responder)
            if existing:
                prompt += "\n\nEXISTING COMMENTS (do not repeat):\n- " + "\n- ".join(existing[:5])
            text = _call_anthropic(prompt)
            if text:
                return GenerationResult(text, "llm", settings.llm_model, _check_output(text, post, responder, existing))
            fallback_reason = "LLM returned empty text"
        except Exception as exc:  # noqa: BLE001 - network, auth, rate limit, parsing...
            log.warning("LLM call failed: %s", type(exc).__name__)  # never log keys or payloads
            fallback_reason = f"LLM unavailable ({type(exc).__name__})"
    elif settings.llm_provider == "anthropic":
        fallback_reason = "LLM_API_KEY not set"
    text = _demo_comment(post, publisher, responder)
    warnings = ["DEMO response (template-generated, not a live LLM output)"] + _check_output(text, post, responder, existing)
    return GenerationResult(text, "demo", None, warnings, fallback_reason)
