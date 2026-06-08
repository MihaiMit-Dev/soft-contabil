from app.semantic.normalize import normalize, tokens


def test_normalize_lowercases_and_strips_diacritics() -> None:
    assert normalize("Venituri din Vânzări") == "venituri din vanzari"


def test_normalize_removes_punctuation_and_collapses_whitespace() -> None:
    assert normalize("  Cheltuieli   administrative,  generale ") == (
        "cheltuieli administrative generale"
    )


def test_normalize_handles_none_and_empty() -> None:
    assert normalize("") == ""
    assert normalize("   ") == ""


def test_tokens_drops_stopwords_and_short_tokens() -> None:
    # "din", "si", "de" are stopwords; single letters are dropped.
    assert tokens("Venituri din vânzări și de servicii") == ["venituri", "vanzari", "servicii"]


def test_tokens_deduplicates_preserving_order() -> None:
    assert tokens("salarii salarii cheltuieli") == ["salarii", "cheltuieli"]
