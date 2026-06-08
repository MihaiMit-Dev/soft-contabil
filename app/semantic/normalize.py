"""Text normalization for matching account names across heterogeneous reports.

Each company labels the same economic account differently ("Sales revenue",
"Venituri din vânzări", "Net sales"). Normalizing to a diacritic-free,
lower-case, stopword-stripped token list gives the mapper a stable basis for
comparison without depending on any external service.
"""

import unicodedata
from re import sub

# Romanian + English connective words that carry no accounting meaning.
STOPWORDS: frozenset[str] = frozenset(
    {
        "din", "de", "si", "la", "cu", "pe", "in", "al", "ale", "a", "ai",
        "the", "of", "and", "to", "for", "from", "net", "total", "alte",
    }
)


def normalize(text: str) -> str:
    """Lower-case, strip diacritics, drop punctuation, collapse whitespace."""
    decomposed = unicodedata.normalize("NFKD", text)
    without_diacritics = "".join(c for c in decomposed if not unicodedata.combining(c))
    cleaned = sub(r"[^a-zA-Z0-9\s]", " ", without_diacritics.lower())
    return sub(r"\s+", " ", cleaned).strip()


def tokens(text: str) -> list[str]:
    """Return meaningful tokens: stopwords and single characters removed, deduped."""
    seen: dict[str, None] = {}
    for tok in normalize(text).split():
        if len(tok) <= 1 or tok in STOPWORDS:
            continue
        seen.setdefault(tok, None)
    return list(seen)
