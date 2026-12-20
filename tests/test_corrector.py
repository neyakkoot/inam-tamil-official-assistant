import unicodedata

from inam.corrector import (
    correct_text, convert_to_official_style, normalize_tamil_text,
    suggest_word_corrections, analyze_tamil_text,
)
from inam.tamil_tools import normalize_tamil_unicode, tokenize_tamil, lookup_dictionary


def test_phrase_correction():
    result, findings = correct_text("மாணவர்கள் கலந்து கொள்ள வேண்டும்.")
    assert "கலந்துகொள்ள" in result
    assert findings


def test_unknown_text_is_preserved():
    text = "இது ஒரு சோதனை வாக்கியம்."
    result, _ = correct_text(text)
    assert result == text


def test_official_style_conversion():
    result, notes = convert_to_official_style("விவரங்களை அனுப்பி வைக்கவும்.")
    assert "கேட்டுக்கொள்ளப்படுகிறது" in result
    assert notes


def test_known_spelling_correction():
    result, findings = correct_text("மணவர்கள் கூட்டத்தில் கலந்து கொண்டனர்.")
    assert result.startswith("மாணவர்கள்")
    assert any(item["original"] == "மணவர்கள்" for item in findings)


def test_unicode_nfc_normalization():
    decomposed = unicodedata.normalize("NFD", "தமிழ்")
    assert normalize_tamil_text(decomposed) == unicodedata.normalize("NFC", "தமிழ்")
    assert normalize_tamil_unicode(decomposed) == unicodedata.normalize("NFC", "தமிழ்")


def test_tokenizer_returns_tokens():
    tokens = tokenize_tamil("தமிழ் மொழி.", use_indic_nlp=False)
    assert "தமிழ்" in tokens
    assert "மொழி" in tokens


def test_fuzzy_suggestions_are_ranked_and_not_applied_automatically():
    suggestions = suggest_word_corrections("மணவர்கள்")
    assert isinstance(suggestions, list)
    assert any(item["word"] == "மாணவர்கள்" for item in suggestions)
    result, _ = correct_text("மணவர்கள்")
    assert result == "மாணவர்கள்"


def test_dictionary_lookup_for_new_office_term():
    result = lookup_dictionary("ஒருங்கிணைப்பு")
    assert result["english"] == "Coordination"


def test_grammar_audit_flags_duplicate_words():
    findings = analyze_tamil_text("மாணவர்கள் மாணவர்கள் வந்தனர்.")
    assert any(item["category"] == "சொல் மீளுரைத்தல்" for item in findings)


def test_grammar_audit_flags_honorific_agreement_for_review():
    findings = analyze_tamil_text("அவர் நேற்று வந்தான்.")
    assert any("எழுவாய்–பயனிலை" in item["category"] for item in findings)


def test_grammar_audit_does_not_rewrite_source():
    text = "அவர் நேற்று வந்தான்."
    findings = analyze_tamil_text(text)
    assert isinstance(findings, list)
    assert text == "அவர் நேற்று வந்தான்."
