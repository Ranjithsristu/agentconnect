"""Lightweight text normalisation used by the relevance engine (no heavy NLP deps)."""
import re

STOPWORDS = frozenset("""
a an the and or but of on in at to for from by with without about as is are was were be been being it its this that
these those get gets got all any each every more most other some such no nor not only own same so than too very can
will just should now also during over under into out up down off again then once here there when where why how what
which who whom our your their his her we you they i me my us them do does did have has had having new one two
""".split())

# Words so common in "offer"-style posts that a match on them alone is weak evidence.
GENERIC_TERMS = frozenset({"offer", "discount", "deal", "sale", "launch", "price", "price", "update", "announce"})

SYNONYMS = {
    "deal": "offer", "promo": "offer", "promotion": "offer", "festival": "festive",
    "deliver": "delivery", "payment": "pay", "payments": "pay", "paying": "pay",
    "restaurant": "food", "meal": "food", "grocery": "food",
    "bike": "motorcycle", "scooter": "motorcycle", "car": "vehicle", "automobile": "vehicle",
}


def stem(token: str) -> str:
    """Very small suffix stemmer: good enough for plural/verb forms in short texts."""
    t = token
    if len(t) > 4 and t.endswith("ies"):
        t = t[:-3] + "y"
    elif len(t) > 4 and t.endswith("ing"):
        t = t[:-3]
    elif len(t) > 4 and t.endswith("es") and not t.endswith("ses"):
        t = t[:-2]
    elif len(t) > 3 and t.endswith("s") and not t.endswith("ss"):
        t = t[:-1]
    elif len(t) > 4 and t.endswith("ed"):
        t = t[:-2]
    return SYNONYMS.get(t, t)


def tokenize(text: str) -> list[str]:
    """Lower-case alphabetic tokens, stopwords removed, stemmed."""
    text = text.lower().replace("cash back", "cashback")
    words = re.findall(r"[a-z][a-z\-]+", text)
    return [stem(w.replace("-", "")) for w in words if w not in STOPWORDS and len(w) > 2]


def token_set(*texts: str) -> set[str]:
    out: set[str] = set()
    for t in texts:
        out.update(tokenize(t))
    return out


def jaccard(a: str, b: str) -> float:
    sa, sb = set(tokenize(a)), set(tokenize(b))
    return len(sa & sb) / len(sa | sb) if sa | sb else 0.0
