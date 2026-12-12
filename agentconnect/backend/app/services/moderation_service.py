"""Rule-based content moderation. Deliberately simple and transparent (no ML claims)."""
import re
from dataclasses import dataclass, field

BLOCK_PATTERNS = {
    "phishing / credential request": r"\b(share|send|give|enter)\b.{0,20}\b(otp|password|pin|cvv|card number)\b",
    "scam language": r"\b(guaranteed returns?|double your money|100% free money|click here to claim)\b",
    "abusive language": r"\b(idiot|stupid|moron|scumbag|dumbass)\b",
    "malicious markup": r"<\s*script|javascript:",
}


@dataclass
class ModerationResult:
    allowed: bool = True
    reasons: list[str] = field(default_factory=list)


def moderate_text(text: str, *, min_len: int = 5) -> ModerationResult:
    res = ModerationResult()
    t = text.strip()
    if len(t) < min_len:
        res.reasons.append("content too short")
    for label, pat in BLOCK_PATTERNS.items():
        if re.search(pat, t, flags=re.I | re.S):
            res.reasons.append(label)
    if len(re.findall(r"https?://", t, flags=re.I)) > 3:
        res.reasons.append("too many links")
    letters = [c for c in t if c.isalpha()]
    if len(letters) > 25 and sum(c.isupper() for c in letters) / len(letters) > 0.7:
        res.reasons.append("excessive capitalisation")
    if re.search(r"(.)\1{9,}", t):
        res.reasons.append("repeated-character spam")
    res.allowed = not res.reasons
    return res
