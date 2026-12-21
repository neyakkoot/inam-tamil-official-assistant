"""
inam/corrector.py – பதிப்பு 4.2
தமிழ் உரைத் திருத்தம்:
- TamilSandhi 20 விதிகள் (12 வல்லினம் சேர்ப்பு + 8 நீக்குதல்)
- Mayangoli mT5 சூழல் சார்ந்த திருத்தம் (optional)
- inam/grammar_rules.py (எழுவாய்–பயனிலை இயைபு & காலப் பொருத்தம்) இணைப்பு
- சொற்களஞ்சியம் + உருபனியல் + அலுவல் மொழிநடை
- விரிவான மொழி ஆய்வு

பிழை தீர்வு (4.2):
- None / non-str return பாதுகாப்பு (TypeError நீக்கம்)
- ஒவ்வொரு படியிலும் isinstance(..., str) சரிபார்ப்பு
- _apply_sandhi() None-ஐத் திருப்பினால் மூல உரையைப் பாதுகாக்கும்
- check_agreement_and_tense() பாதுகாப்பான இணைப்பு (ImportError தடுப்பு)
"""

from __future__ import annotations

import re
import unicodedata
from functools import lru_cache


# ===========================================================================
# 0. எழுவாய்–பயனிலை & காலப் பொருத்த விதிகள் (inam/grammar_rules.py)
# ===========================================================================
try:
    from inam.grammar_rules import check_agreement_and_tense
    _GRAMMAR_RULES_AVAILABLE = True
except Exception:
    _GRAMMAR_RULES_AVAILABLE = False
    check_agreement_and_tense = None


# ===========================================================================
# 1. TamilSandhi – வெளிப்புற தொகுப்பு (12 சேர்ப்பு + 8 நீக்குதல்)
# ===========================================================================
try:
    from tamilsandhi import check_sandhi as _tamilsandhi_check
    _TAMILSANDHI_AVAILABLE = True
except Exception:
    _TAMILSANDHI_AVAILABLE = False
    _tamilsandhi_check = None


# ===========================================================================
# 2. TamilMayangoliSpell – mT5 மாதிரி (optional)
# ===========================================================================
_MAYANGOLI_MODEL = None
_MAYANGOLI_AVAILABLE = False


def _load_mayangoli_model():
    global _MAYANGOLI_MODEL, _MAYANGOLI_AVAILABLE
    if _MAYANGOLI_MODEL is not None:
        return _MAYANGOLI_MODEL
    try:
        from transformers import pipeline
        _MAYANGOLI_MODEL = pipeline(
            "text2text-generation",
            model="TamilGeekGirl/TamilMayangoliSpell-mT5",
            max_length=128,
        )
        _MAYANGOLI_AVAILABLE = True
        return _MAYANGOLI_MODEL
    except Exception:
        _MAYANGOLI_AVAILABLE = False
        return None


def mayangoli_correct(text: str) -> tuple[str, list[dict]]:
    """சூழல் சார்ந்த மயங்கொலி திருத்தம் (mT5)."""
    if not isinstance(text, str) or not text.strip():
        return (text if isinstance(text, str) else ""), []
    model = _load_mayangoli_model()
    if model is None:
        return text, []
    try:
        result = model(text, do_sample=False)
        if not result or not isinstance(result, list):
            return text, []
        corrected = (result[0].get("generated_text") or "").strip()
        if corrected and corrected != text:
            return corrected, [{
                "category": "மயங்கொலி திருத்தம் (mT5)",
                "original": text,
                "suggestion": corrected,
                "reason": "சூழல் சார்ந்த மயங்கொலி (ல/ள/ழ, ர/ற, ந/ன/ண) திருத்தம்.",
            }]
    except Exception:
        pass
    return text, []


# ===========================================================================
# 3. விரிவான சொற்களஞ்சியம்
# ===========================================================================
TAMIL_LEXICON_CORRECTIONS: dict[str, tuple[str, str]] = {
    "பயிற்சிகளிள்": ("பயிற்சிகளில்", "ஏழாம் வேற்றுமை '-இல்' – 'ல்' வரவேண்டும்."),
    "மணவர்": ("மாணவர்", "நெடில் 'மா' வரவேண்டும்."),
    "மணவர்கள்": ("மாணவர்கள்", "நெடில் 'மா' வரவேண்டும்."),
    "மணவர்களின்": ("மாணவர்களின்", "நெடில் 'மா' வரவேண்டும்."),
    "வனக்கம்": ("வணக்கம்", "டண்ணகர 'ண' வரவேண்டும்."),
    "அபொது": ("அப்போது", "நெடில் 'போ' + ஒற்று மிகுதல்."),
    "அப்பொழுது": ("அப்போது", "தற்கால அலுவல் நடையில் எளிமையான வடிவம்."),
    "அனைது": ("அனைத்து", "வல்லின ஒற்று மிகுதல்."),
    "தவராது": ("தவறாது", "வல்லின 'ற' வரவேண்டும்."),
    "தவராமல்": ("தவறாமல்", "வல்லின 'ற' வரவேண்டும்."),
    "அரிகை": ("அறிக்கை", "வல்லின 'றி' + ஒற்று மிகுதல்."),
    "விழக்கம்": ("விளக்கம்", "பொது ளகரம் 'ள' வரவேண்டும்."),
    "விபரம்": ("விவரம்", "தூய தமிழ் அலுவல் சொல் 'விவரம்'."),
    "விபரங்கள்": ("விவரங்கள்", "தூய தமிழ் அலுவல் சொல் 'விவரங்கள்'."),
    "சம்மந்தப்பட்ட": ("சம்பந்தப்பட்ட", "சரியான எழுத்துக்கூட்டல் 'சம்பந்தப்பட்ட'."),
    "சம்மந்தமாக": ("தொடர்பாக", "தூய தமிழ் அலுவல் சொல் 'தொடர்பாக'."),
    "காலக்கெடுவிற்குள்": ("காலக்கெடுவுக்குள்", "இயல்பான நான்காம் வேற்றுமை புணர்ச்சி."),
    "நடவடிகை": ("நடவடிக்கை", "வல்லின ஒற்று 'க்' மிகுதல்."),
    "நடவடிகைகள்": ("நடவடிக்கைகள்", "வல்லின ஒற்று 'க்' மிகுதல்."),
    "கல்லுரி": ("கல்லூரி", "நெடில் 'லூ' வரவேண்டும்."),
    "பல்கலைகழகம்": ("பல்கலைக்கழகம்", "வல்லின ஒற்று 'க்' மிகுதல்."),
    "துரை": ("துறை", "வல்லின 'றை' வரவேண்டும்."),
    "துரையின்": ("துறையின்", "வல்லின 'றை' வரவேண்டும்."),
    "ஆசியர்": ("ஆசிரியர்", "சரியான எழுத்துக்கூட்டல்."),
    "பேராசியர்": ("பேராசிரியர்", "சரியான எழுத்துக்கூட்டல்."),
    "எழுத": ("எழுது", "வினைமுற்று வடிவம் 'எழுது' (அல்லது 'எழுதவும்')."),
    "பிழைகள": ("பிழைகள்", "பன்மை விகுதி 'கள்' வரவேண்டும்."),
    "கொண்டு": ("கொண்டு", "தேவையற்ற மேற்கோள் – 'ொ' ஒற்றைக் குறியீடு."),
    "ொ": ("ொ", "ஒற்றைக் குறியீடு 'ொ'."),
    "ோ": ("ோ", "ஒற்றைக் குறியீடு 'ோ'."),
    "பண்ணு": ("செய்யவும்", "பேச்சுவழக்கு → அலுவல் நடை."),
    "பண்ணுங்க": ("செய்யவும்", "பேச்சுவழக்கு → அலுவல் நடை."),
    "சொல்லுங்க": ("தெரிவிக்கவும்", "பேச்சுவழக்கு → அலுவல் நடை."),
    "குடுங்க": ("வழங்கவும்", "பேச்சுவழக்கு → அலுவல் நடை."),
    "போகணும்": ("செல்ல வேண்டும்", "பேச்சுவழக்கு → அலுவல் நடை."),
    "வரணும்": ("வர வேண்டும்", "பேச்சுவழக்கு → அலுவல் நடை."),
    "இருக்கணும்": ("இருக்க வேண்டும்", "பேச்சுவழக்கு → அலுவல் நடை."),
    "செய்யணும்": ("செய்ய வேண்டும்", "பேச்சுவழக்கு → அலுவல் நடை."),
    "இருக்கிறது": ("உள்ளது", "அலுவல் நடையில் 'உள்ளது' சிறந்தது."),
    "இருக்கின்றது": ("உள்ளது", "அலுவல் நடையில் 'உள்ளது' சிறந்தது."),
    "இருக்கிறார்கள்": ("உள்ளனர்", "அலுவல் நடையில் 'உள்ளனர்' சிறந்தது."),
    "இருக்கின்றனர்": ("உள்ளனர்", "அலுவல் நடையில் 'உள்ளனர்' சிறந்தது."),
}

# ===========================================================================
# 4. பல சொல் தொடர் விதிகள்
# ===========================================================================
PHRASE_RULES: list[tuple[str, str, str]] = [
    ("தயவு செய்து", "தயவுசெய்து", "இணைத்து எழுத வேண்டிய வினையெச்சத் தொடர்."),
    ("கேட்டுக் கொள்ளப்படுகிறார்கள்", "கேட்டுக்கொள்ளப்படுகிறார்கள்", "இணைத்து எழுத வேண்டிய கூட்டுவினை."),
    ("கேட்டுக் கொள்ளப்படுகிறது", "கேட்டுக்கொள்ளப்படுகிறது", "இணைத்து எழுத வேண்டிய கூட்டுவினை."),
    ("கலந்து கொள்ளுமாறு", "கலந்துகொள்ளுமாறு", "வினையெச்சத் தொடர் இணைத்து எழுதப்பட வேண்டும்."),
    ("கலந்து கொள்ள", "கலந்துகொள்ள", "வினையெச்சத் தொடர் இணைத்து எழுதப்பட வேண்டும்."),
    ("அனுப்பி வைக்க", "அனுப்பிவைக்க", "கூட்டுவினை இணைத்து எழுதப்பட வேண்டும்."),
    ("நடைபெற இருக்கின்ற", "நடைபெறவுள்ள", "அலுவல் மொழியில் சுருக்கமான எதிர்காலக் குறிப்பு."),
    ("மேற்கொள்ள வேண்டும்", "மேற்கொள்ளப்பட வேண்டும்", "செயப்பாட்டு வினை அலுவல் வடிவம்."),
]

# ===========================================================================
# 5. உருபனியல் விகுதி விதிகள்
# ===========================================================================
MORPHOLOGICAL_SUFFIX_RULES: list[tuple[str, str, str]] = [
    (r"(\S+)களிள்\b", r"\1களில்", "பன்மை '-கள்' + ஏழாம் வேற்றுமை '-இல்' = '-களில்'."),
    (r"(\S+)த்திள்\b", r"\1த்தில்", "ஏழாம் வேற்றுமை '-இல்' – 'ல்' வரவேண்டும்."),
    (r"(\S+)ட்டிள்\b", r"\1ட்டில்", "ஏழாம் வேற்றுமை '-இல்' – 'ல்' வரவேண்டும்."),
    (r"(\S+)விற்குள்\b", r"\1வுக்குள்", "உகர ஈற்றுச் சொல் + '-க்கு' = '-வுக்குள்'."),
]


# ===========================================================================
# 6. சந்திப் பிழை விதிகள் – TamilSandhi fallback
# ===========================================================================
def _vallinam_otru(char: str) -> str:
    return {"க": "க்", "ச": "ச்", "த": "த்", "ப": "ப்"}.get(char, "")


SANDHI_PATTERNS_FALLBACK: list[tuple[str, object, str]] = [
    (r"(\S+ஐ|\S+ளை|\S+யை|\S+தை|\S+னை|\S+றை|\S+வை|\S+கை|\S+சை|\S+பை)\s+([கசதப])",
     lambda m: f"{m.group(1)}{_vallinam_otru(m.group(2))} {m.group(2)}",
     "இரண்டாம் வேற்றுமை உருபு ('ஐ') விரிந்து வரும்போது வல்லினம் மிகும்."),
    (r"(\S+க்கு|\S+ற்கு|\S+உக்கு)\s+([கசதப])",
     lambda m: f"{m.group(1)}{_vallinam_otru(m.group(2))} {m.group(2)}",
     "நான்காம் வேற்றுமை உருபு ('கு') விரிந்து வரும்போது வல்லினம் மிகும்."),
    (r"\b(மிக|பல|சில|அந்த|இந்த|எந்த)\s+([கசதப])",
     lambda m: f"{m.group(1)}{_vallinam_otru(m.group(2))} {m.group(2)}",
     "சுட்டு, வினா மற்றும் குறிப்புப் பெயரடைகளின் பின் வல்லினம் மிகும்."),
    (r"\b(இன்றி|பற்றி|குறித்து|தவிர்த்து|அடுத்து|தொடர்ந்து|சேர்த்து|வைத்து)\s+([கசதப])",
     lambda m: f"{m.group(1)}{_vallinam_otru(m.group(2))} {m.group(2)}",
     "இகர, உகர ஈற்று வினையெச்சங்களின் பின் வல்லினம் மிகும்."),
]


def _apply_sandhi(text: str) -> tuple[str, list[dict]]:
    """
    TamilSandhi தொகுப்பு இருந்தால் அதைப் பயன்படுத்து (20 விதிகள்).
    None / non-str return ஆனால் மூல உரையைப் பாதுகாக்கும்.
    """
    if not isinstance(text, str):
        text = "" if text is None else str(text)

    findings: list[dict] = []

    if _TAMILSANDHI_AVAILABLE and _tamilsandhi_check is not None:
        try:
            ts_result = _tamilsandhi_check(text)
            if isinstance(ts_result, tuple) and len(ts_result) >= 1:
                corrected = ts_result[0]
            elif isinstance(ts_result, str):
                corrected = ts_result
            else:
                corrected = None

            if isinstance(corrected, str) and corrected != text:
                findings.append({
                    "category": "சந்திப் பிழை (TamilSandhi – 20 விதிகள்)",
                    "original": text[:120],
                    "suggestion": corrected[:120],
                    "reason": "தொல்காப்பியம்/நன்னூல் அடிப்படையிலான 12 வல்லினம் சேர்ப்பு + 8 நீக்குதல் விதிகள்.",
                })
                return corrected, findings
            elif isinstance(corrected, str):
                return corrected, findings
        except Exception:
            pass

    # Fallback – உள்ளூர் 4 விதிகள்
    result = text
    for pattern, repl_fn, reason in SANDHI_PATTERNS_FALLBACK:
        try:
            matches = list(re.finditer(pattern, result))
            for m in matches:
                orig_phrase = m.group(0)
                new_phrase = repl_fn(m)
                if isinstance(new_phrase, str) and orig_phrase != new_phrase:
                    findings.append({
                        "category": "சந்திப் பிழை (உள்ளூர் விதிகள்)",
                        "original": orig_phrase,
                        "suggestion": new_phrase,
                        "reason": reason,
                    })
            result = re.sub(pattern, repl_fn, result)
        except Exception:
            continue
    if not isinstance(result, str):
        result = text
    return result, findings


# ===========================================================================
# 7. அலுவல் மொழிநடை விதிகள்
# ===========================================================================
OFFICIAL_STYLE_RULES: list[tuple[str, str, str]] = [
    ("அனுப்பிவைக்க வேண்டும்", "அனுப்பிவைக்குமாறு கேட்டுக்கொள்ளப்படுகிறது", "கோரிக்கைத் தன்மையுள்ள மரியாதையான அலுவல் மொழிநடை."),
    ("அனுப்பி வைக்க வேண்டும்", "அனுப்பிவைக்குமாறு கேட்டுக்கொள்ளப்படுகிறது", "கோரிக்கைத் தன்மையுள்ள மரியாதையான அலுவல் மொழிநடை."),
    ("அனுப்பி வைக்கவும்", "அனுப்பிவைக்குமாறு கேட்டுக்கொள்ளப்படுகிறது", "கோரிக்கைத் தன்மையுள்ள மரியாதையான அலுவல் மொழிநடை."),
    ("தெரிவிக்கவும்", "தெரிவிக்குமாறு கேட்டுக்கொள்ளப்படுகிறது", "மரியாதையான அலுவல் மொழிநடை."),
    ("செய்து தரவும்", "செய்துதருமாறு கேட்டுக்கொள்ளப்படுகிறது", "கோரிக்கையை அலுவல் மொழியில் அமைத்தல்."),
    ("கலந்து கொள்ள வேண்டும்", "கலந்துகொள்ளுமாறு அறிவுறுத்தப்படுகிறது", "அறிவுறுத்தல் சார்ந்த அலுவல் மொழிநடை."),
    ("கலந்துகொள்ள வேண்டும்", "கலந்துகொள்ளுமாறு அறிவுறுத்தப்படுகிறது", "அறிவுறுத்தல் சார்ந்த அலுவல் மொழிநடை."),
    ("சமர்ப்பிக்க வேண்டும்", "சமர்ப்பிக்குமாறு கேட்டுக்கொள்ளப்படுகிறது", "அலுவல் கோரிக்கை நடை."),
]


# ===========================================================================
# Internal pipeline – அனைத்தும் str உறுதிப்படுத்தல்
# ===========================================================================
def _ensure_str(value) -> str:
    if isinstance(value, str):
        return value
    return "" if value is None else str(value)


def _apply_lexicon(text: str) -> tuple[str, list[dict]]:
    text = _ensure_str(text)
    findings: list[dict] = []

    def replace_token(match: re.Match) -> str:
        word = match.group(0)
        if word in TAMIL_LEXICON_CORRECTIONS:
            corrected, reason = TAMIL_LEXICON_CORRECTIONS[word]
            if corrected != word:
                findings.append({
                    "category": "சொல் / எழுத்து மயக்கத் திருத்தம்",
                    "original": word,
                    "suggestion": corrected,
                    "reason": reason,
                })
                return corrected
        return word

    try:
        result = re.sub(r"[\u0B80-\u0BFF]+", replace_token, text)
    except Exception:
        result = text
    return _ensure_str(result), findings


def _apply_morphology(text: str) -> tuple[str, list[dict]]:
    text = _ensure_str(text)
    result = text
    findings: list[dict] = []
    for pattern, repl, reason in MORPHOLOGICAL_SUFFIX_RULES:
        try:
            for m in re.finditer(pattern, result):
                orig_word = m.group(0)
                new_word = re.sub(pattern, repl, orig_word)
                if orig_word != new_word:
                    findings.append({
                        "category": "உருபனியல் / விகுதிப் பகுப்பாய்வு",
                        "original": orig_word,
                        "suggestion": new_word,
                        "reason": reason,
                    })
            result = re.sub(pattern, repl, result)
        except Exception:
            continue
    return _ensure_str(result), findings


def _apply_phrases(text: str, rules, category: str) -> tuple[str, list[dict]]:
    text = _ensure_str(text)
    result = text
    findings: list[dict] = []
    for old, new, reason in rules:
        if old != new and old in result:
            result = result.replace(old, new)
            findings.append({
                "category": category,
                "original": old,
                "suggestion": new,
                "reason": reason,
            })
    return _ensure_str(result), findings


# ===========================================================================
# Public API
# ===========================================================================
def normalize_tamil_text(text: str) -> str:
    if not isinstance(text, str):
        raise TypeError("text must be a string")
    return unicodedata.normalize("NFC", text)


@lru_cache(maxsize=1)
def _load_optional_fuzzy_backend():
    try:
        from rapidfuzz import process, fuzz
        return process, fuzz
    except Exception:
        return None


def suggest_word_corrections(word: str, limit: int = 5, score_cutoff: int = 72) -> list[dict]:
    word = normalize_tamil_text(_ensure_str(word).strip())
    if not word or not re.fullmatch(r"[\u0B80-\u0BFF]+", word):
        return []
    try:
        from inam.tamil_tools import TAMIL_DICTIONARY
        vocabulary = list(TAMIL_DICTIONARY.keys())
    except Exception:
        vocabulary = []
    vocabulary = sorted(set(vocabulary) | {v[0] for v in TAMIL_LEXICON_CORRECTIONS.values()})

    backend = _load_optional_fuzzy_backend()
    if backend:
        process, fuzz = backend
        try:
            matches = process.extract(word, vocabulary, scorer=fuzz.WRatio, limit=limit, score_cutoff=score_cutoff)
            return [{"word": candidate, "score": round(float(score), 1)} for candidate, score, _ in matches]
        except Exception:
            pass

    def distance(a: str, b: str) -> int:
        previous = list(range(len(b) + 1))
        for i, ca in enumerate(a, 1):
            current = [i]
            for j, cb in enumerate(b, 1):
                current.append(min(current[-1] + 1, previous[j] + 1, previous[j - 1] + (ca != cb)))
            previous = current
        return previous[-1]

    ranked: list[dict] = []
    for candidate in vocabulary:
        score = 100 * (1 - distance(word, candidate) / max(len(word), len(candidate), 1))
        if score >= score_cutoff:
            ranked.append({"word": candidate, "score": round(score, 1)})
    return sorted(ranked, key=lambda item: item["score"], reverse=True)[:limit]


def correct_text(text: str) -> tuple[str, list[dict]]:
    """
    தீர்மானிக்கக்கூடிய உயர்-நம்பிக்கை விதிகளைப் பயன்படுத்து.
    ஒவ்வொரு படியிலும் result நிச்சயம் str என உறுதிப்படுத்தப்படுகிறது.
    """
    if text is None:
        text = ""
    if not isinstance(text, str):
        text = str(text)
    text = normalize_tamil_text(text)
    findings: list[dict] = []

    # 1. Lexicon
    result, lex_findings = _apply_lexicon(text)
    result = _ensure_str(result)
    findings.extend(lex_findings)

    # 2. Morphology
    result, morph_findings = _apply_morphology(result)
    result = _ensure_str(result)
    findings.extend(morph_findings)

    # 3. Phrases
    result, phrase_findings = _apply_phrases(result, PHRASE_RULES, "சொற்றொடர் / சொல் இணைப்பு")
    result = _ensure_str(result)
    findings.extend(phrase_findings)

    # 4. Sandhi – TamilSandhi (20 விதிகள்) அல்லது fallback
    result, sandhi_findings = _apply_sandhi(result)
    result = _ensure_str(result)
    findings.extend(sandhi_findings)

    # 5. Mayangoli – mT5 (optional)
    if _MAYANGOLI_AVAILABLE:
        try:
            result, maya_findings = mayangoli_correct(result)
            result = _ensure_str(result)
            findings.extend(maya_findings)
        except Exception:
            result = _ensure_str(result)

    # 6. Whitespace – result நிச்சயம் str
    result = _ensure_str(result)
    try:
        normalized = re.sub(r"[ \t]{2,}", " ", result)
    except Exception:
        normalized = result
    if normalized != result:
        findings.append({
            "category": "இடைவெளி சீரமைப்பு",
            "original": "இரட்டை / பல இடைவெளிகள்",
            "suggestion": "ஒற்றை இடைவெளி",
            "reason": "அடுத்தடுத்த தேவையற்ற இடைவெளிகள் சீரமைக்கப்பட்டன.",
        })
        result = normalized

    # 7. Punctuation
    result = _ensure_str(result)
    try:
        punct_fixed = re.sub(r"\s+([,.;:!?])", r"\1", result)
    except Exception:
        punct_fixed = result
    if punct_fixed != result:
        findings.append({
            "category": "நிறுத்தற்குறி சீரமைப்பு",
            "original": "நிறுத்தற்குறிக்கு முன் இடைவெளி",
            "suggestion": "இடைவெளி நீக்கப்பட்டது",
            "reason": "காற்புள்ளி, முற்றுப்புள்ளிக்கு முன் இடைவெளி இருக்கக் கூடாது.",
        })
        result = punct_fixed

    return _ensure_str(result), findings


def convert_to_official_style(text: str) -> tuple[str, list[str]]:
    text = _ensure_str(text)
    result, findings = _apply_phrases(text, OFFICIAL_STYLE_RULES, "அலுவல் மொழிநடை")
    result = _ensure_str(result)

    if not findings:
        findings = [{
            "category": "அலுவல் மொழிநடை",
            "original": "குறிப்பிட்ட மாற்றம் இல்லை",
            "suggestion": "ஏற்கெனவே அலுவல் நடையில் உள்ளது",
            "reason": "மேலும் மெருகூட்ட 'கலப்பின AI திருத்தம்' பொத்தானைப் பயன்படுத்தலாம்.",
        }]

    notes = [
        f"{item['original']} → {item['suggestion']}: {item['reason']}"
        for item in findings
    ]
    return result, notes


def analyze_tamil_text(text: str) -> list[dict]:
    """
    Conservative spelling/grammar/style diagnostics.
    IMPORTANT: correct_text()-ஐ உள்ளே அழைக்காது (இரட்டிப்பு நீக்கம்).
    """
    if text is None:
        return []
    if not isinstance(text, str):
        text = str(text)
    text = normalize_tamil_text(text)
    findings: list[dict] = []
    if not text.strip():
        return findings

    # 1. Known orthographic corrections (lexicon only)
    _, known = _apply_lexicon(text)
    findings.extend(known)

    # 2. Consecutive duplicate words
    for match in re.finditer(r"([\u0B80-\u0BFF]+)\s+\1", text):
        word = match.group(1)
        findings.append({
            "category": "சொல் மீளுரைத்தல்",
            "original": match.group(0),
            "suggestion": word,
            "reason": "அடுத்தடுத்து ஒரே சொல் இருமுறை வந்துள்ளது. ஒன்றை நீக்கிப் பார்க்கவும்.",
        })

    # 3. Subject-Verb Agreement & Tense Consistency (inam/grammar_rules.py)
    if _GRAMMAR_RULES_AVAILABLE and check_agreement_and_tense is not None:
        try:
            grammar_findings = check_agreement_and_tense(text)
            if isinstance(grammar_findings, list):
                findings.extend(grammar_findings)
        except Exception:
            pass

    # 4. Conservative agreement warnings (Regex fallback / கூடுதல் சரிபார்ப்பு)
    agreement_patterns = [
        (r"அவர்\s+[^.!?\n]{0,45}?(?:வந்தான்|சென்றான்|செய்தான்|கூறினான்)",
         "அவர் … வந்தார் / சென்றார் / செய்தார் / கூறினார்",
         "மரியாதை ஒருமைச் சுட்டுப்பெயரான ‘அவர்’ உடன் வினைச்சொல் மரியாதை வடிவில் வருகிறதா எனச் சரிபார்க்கவும்."),
        (r"அவர்கள்\s+[^.!?\n]{0,45}?(?:வந்தான்|சென்றான்|செய்தான்|கூறினான்)",
         "அவர்கள் … வந்தார்கள் / சென்றார்கள் / செய்தார்கள் / கூறினார்கள்",
         "‘அவர்கள்’ என்ற பன்மை எழுவாயுடன் வினைச்சொல் பன்மை வடிவில் வருகிறதா எனச் சரிபார்க்கவும்."),
    ]
    for pattern, suggestion, reason in agreement_patterns:
        for match in re.finditer(pattern, text):
            findings.append({
                "category": "எழுவாய்–பயனிலை ஒற்றுமை (சரிபார்க்கவும்)",
                "original": match.group(0),
                "suggestion": suggestion,
                "reason": reason + " இது தானியங்கி திருத்தம் அல்ல; சூழலைப் பார்த்து உறுதிப்படுத்தவும்.",
            })

    # 5. Repeated punctuation & spacing
    for match in re.finditer(r"([,;:!?。])\1+", text):
        findings.append({
            "category": "நிறுத்தற்குறி",
            "original": match.group(0),
            "suggestion": match.group(1),
            "reason": "ஒரே நிறுத்தற்குறி தொடர்ச்சியாகப் பலமுறை வந்துள்ளது.",
        })

    for match in re.finditer(r"[ \t]+([,.;:!?])", text):
        findings.append({
            "category": "நிறுத்தற்குறி இடைவெளி",
            "original": match.group(0),
            "suggestion": match.group(1),
            "reason": "நிறுத்தற்குறிக்கு முன் உள்ள தேவையற்ற இடைவெளியை நீக்கலாம்.",
        })

    # 6. Dictionary-based word suggestions
    tamil_words = re.findall(r"[\u0B80-\u0BFF]+", text)
    try:
        from inam.tamil_tools import TAMIL_DICTIONARY
        known_words = set(TAMIL_DICTIONARY)
    except Exception:
        known_words = set()
    for word in tamil_words:
        if known_words and word not in known_words and len(word) >= 4:
            suggestions = suggest_word_corrections(word, limit=2, score_cutoff=88)
            if suggestions:
                findings.append({
                    "category": "அகராதி அடிப்படையிலான சொல் பரிந்துரை",
                    "original": word,
                    "suggestion": " / ".join(item["word"] for item in suggestions),
                    "reason": "இந்தச் சொல் அகராதியில் நேரடியாகக் கிடைக்கவில்லை. நெருக்கமான சொற்கள் மட்டும் பரிந்துரைக்கப்படுகின்றன.",
                })

    # 7. Deduplicate
    unique: list[dict] = []
    seen = set()
    for item in findings:
        key = (item["category"], item["original"], item["suggestion"])
        if key not in seen:
            seen.add(key)
            unique.append(item)
    return unique
"""
inam/grammar_rules.py – பதிப்பு 2.0
எழுவாய் – பயனிலை இயைபு (Subject-Verb Agreement) &
காலம் – வினைமுற்றுப் பொருத்தம் (Tense Consistency):

1. விதிமுறை அடிப்படையிலான கண்டறிதல் (Rule-based Detection)
2. வினைமுற்று விகுதி தானியங்கி திருத்தி (Safe Suffix Rewriting)
   எ.கா: 'நான் புத்தகம் வாசிக்கிறோம்' -> 'நான் புத்தகம் வாசிக்கிறேன்'
3. Optional Char-level N-gram ML Hook (LogisticRegression மாதிரி இருந்தால்)
"""

from __future__ import annotations

import re

# ===========================================================================
# 1. காலக் குறிப்புச் சொற்கள் & திணை–பால்–எண்–இட விகுதிகள்
# ===========================================================================
TENSE_RELATED_WORDS: dict[str, list[str]] = {
    "past": [
        "நேற்று", "நேற்றைய", "முந்தினம்", "முன்பு",
        "கடந்த", "முன்னர்", "ஏற்கனவே",
    ],
    "present": [
        "இன்று", "இப்பொழுது", "இப்போது", "இன்றைக்கு",
        "தற்போது", "தற்போதைய", "இவ்வேளையில்",
    ],
    "future": [
        "நாளை", "நாளைக்கு", "எதிர்காலம்", "எதிர்வரும்",
        "எதிர்காலத்தில்", "பின்னர்", "அடுத்த",
    ],
}

TENSE_ENDING_WORDS: dict[str, dict[str, list[str]]] = {
    "past": {
        "நான்": ["தேன்", "றேன்", "னேன்", "டேன்"],
        "நாம்": ["தோம்", "றோம்", "னோம்", "டோம்"],
        "நாங்கள்": ["தோம்", "றோம்", "னோம்", "டோம்"],
        "நீ": ["தாய்", "றாய்", "னாய்", "டாய்"],
        "நீங்கள்": ["தீர்கள்", "றீர்கள்", "னீர்கள்", "டீர்கள்"],
        "அவன்": ["தான்", "றான்", "னான்", "டான்"],
        "அவள்": ["தாள்", "றாள்", "னாள்", "டாள்"],
        "அவர்": ["தார்", "றார்", "னார்", "டார்"],
        "அவர்கள்": ["தார்கள்", "றார்கள்", "னார்கள்", "டனர்", "டார்கள்"],
        "அது": ["தது", "றது", "யது", "டது"],
        "அவை": ["தன", "றன", "டின", "டன"],
        "அவைகள்": ["தன", "றன", "டின", "டன"],
    },
    "present": {
        "நான்": ["கிறேன்", "கின்றேன்"],
        "நாம்": ["கிறோம்", "கின்றோம்"],
        "நாங்கள்": ["கிறோம்", "கின்றோம்"],
        "நீ": ["கிறாய்", "கின்றாய்"],
        "நீங்கள்": ["கிறீர்கள்", "கின்றீர்கள்"],
        "அவன்": ["கிறான்", "கின்றான்"],
        "அவள்": ["கிறாள்", "கின்றாள்"],
        "அவர்": ["கிறார்", "கின்றார்"],
        "அவர்கள்": ["கிறார்கள்", "கின்றார்கள்"],
        "அது": ["கிறது", "கின்றது"],
        "அவை": ["கின்றன", "கிறன"],
        "அவைகள்": ["கின்றன", "கிறன"],
    },
    "future": {
        "நான்": ["பேன்", "வேன்"],
        "நாம்": ["போம்", "வோம்"],
        "நாங்கள்": ["போம்", "வோம்"],
        "நீ": ["பாய்", "வாய்"],
        "நீங்கள்": ["பீர்கள்", "வீர்கள்"],
        "அவன்": ["பான்", "வான்"],
        "அவள்": ["பாள்", "வாள்"],
        "அவர்": ["பார்", "வார்"],
        "அவர்கள்": ["பார்கள்", "வார்கள்"],
        "அது": ["கும்", "லும்"],
        "அவை": ["கும்", "லும்"],
        "அவைகள்": ["கும்", "லும்"],
    },
}

# விகுதி நேரடி மாற்ற அட்டவணை (வினைமுற்றின் அடிப்பகுதி மாறாமல் விகுதியை மட்டும் மாற்ற)
PERSONAL_SUFFIX_MAP: dict[str, dict[str, str]] = {
    "past": {
        "நான்": "ேன்", "நாம்": "ோம்", "நாங்கள்": "ோம்",
        "நீ": "ாய்", "நீங்கள்": "ீர்கள்",
        "அவன்": "ான்", "அவள்": "ாள்", "அவர்": "ார்",
        "அவர்கள்": "ார்கள்", "அது": "து", "அவை": "ன", "அவைகள்": "ன",
    },
    "present": {
        "நான்": "ேன்", "நாம்": "ோம்", "நாங்கள்": "ோம்",
        "நீ": "ாய்", "நீங்கள்": "ீர்கள்",
        "அவன்": "ான்", "அவள்": "ாள்", "அவர்": "ார்",
        "அவர்கள்": "ார்கள்", "அது": "து", "அவை": "ன", "அவைகள்": "ன",
    },
    "future": {
        "நான்": "ேன்", "நாம்": "ோம்", "நாங்கள்": "ோம்",
        "நீ": "ாய்", "நீங்கள்": "ீர்கள்",
        "அவன்": "ான்", "அவள்": "ாள்", "அவர்": "ார்",
        "அவர்கள்": "ார்கள்",
    },
}

TENSE_LABELS = {
    "past": "இறந்தகாலம்",
    "present": "நிகழ்காலம்",
    "future": "எதிர்காலம்",
}

# விகுதிகளை நீளமான வரிசையில் அடுக்குதல் (எ.கா: 'கின்றார்கள்' -> 'கிறார்கள்' -> 'கிறேன்')
_ALL_ENDINGS_SORTED: list[tuple[str, str]] = sorted(
    [
        (end, tense)
        for tense, pmap in TENSE_ENDING_WORDS.items()
        for ends in pmap.values()
        for end in ends
    ],
    key=lambda x: len(x[0]),
    reverse=True,
)
from inam.dl_engine import (
    clean_tamil_text,
    check_subject_verb_agreement,
    OptionalDeepLearningCorrector,
)

# உங்கள் correct_text() அல்லது analyze_text() செயலியின் உள்ளே:
agreement_issues = check_subject_verb_agreement(text)
for item in agreement_issues:
    # findings / suggestions பட்டியலில் சேர்க்கவும்
    suggestions.append({
        "type": "இலக்கண இயைபு (Subject-Verb Agreement)",
        "wrong": item["original"],
        "correct": item["suggested"],
        "reason": item["rule"]
    })

def _detect_tense_from_adverb(tokens: list[str]) -> str | None:
    for tense, words in TENSE_RELATED_WORDS.items():
        if any(w in tokens for w in words):
            return tense
    return None


def _detect_verb_tense_and_suffix(verb: str) -> tuple[str | None, str | None]:
    for end, tense in _ALL_ENDINGS_SORTED:
        if verb.endswith(end):
            return tense, end
    return None, None


def _find_subject_pronoun(tokens: list[str]) -> str | None:
    all_pronouns = list(TENSE_ENDING_WORDS["present"].keys())
    for tok in tokens:
        if tok in all_pronouns:
            return tok
    return None


def _rewrite_verb_suffix(verb: str, verb_tense: str, matched_suffix: str, subject: str) -> str | None:
    """
    வினைமுற்றின் கால இடைநிலை (எ.கா: கிற, த, ற, ன, வ) மாறாமல்,
    தவறான பால்/எண்/இட விகுதியை மட்டும் மாற்றித் திருத்தும்.
    எ.கா: 'வாசிக்கிறோம்' (நான்) -> 'வாசிக்கிறேன்'
          'வாசிக்கிறான்' (அவள்) -> 'வாசிக்கிறாள்'
    """
    if verb_tense not in PERSONAL_SUFFIX_MAP:
        return None
    target_personal = PERSONAL_SUFFIX_MAP[verb_tense].get(subject)
    if not target_personal:
        return None

    # 'கிறேன்' / 'கிறோம்' போன்ற நிகழ்கால விகுதிகள்
    if verb_tense == "present":
        if "கின்ற" in matched_suffix:
            stem = verb[:-len(matched_suffix)]
            return f"{stem}கின்ற{target_personal}"
        if "கிற" in matched_suffix:
            stem = verb[:-len(matched_suffix)]
            return f"{stem}கிற{target_personal}"

    # இறந்தகாலம் / எதிர்காலம்: கடைசி உயிர்மெய் + ன்/ம்/ய்/ர்/ள்/ர்கள் பகுதியை மட்டும் மாற்றுதல்
    for old_end in ("ார்கள்", "ீர்கள்", "ேன்", "ோம்", "ாய்", "ான்", "ாள்", "ார்"):
        if verb.endswith(old_end):
            stem = verb[:-len(old_end)]
            return f"{stem}{target_personal}"

    return None


def check_agreement_and_tense(text: str) -> list[dict]:
    """
    வாக்கியங்களைப் பிரித்து எழுவாய்–பயனிலை இயைபு மற்றும்
    காலப் பொருத்தப் பிழைகளைத் திருத்தப் பரிந்துரையுடன் திருப்பித் தரும்.
    """
    findings: list[dict] = []
    sentences = [s.strip() for s in re.split(r"[.!?।]+", text) if s.strip()]

    for sent in sentences:
        tokens = re.findall(r"[\u0B80-\u0BFF]+", sent)
        if len(tokens) < 2:
            continue

        subject = _find_subject_pronoun(tokens)
        verb = tokens[-1]
        verb_tense, matched_suffix = _detect_verb_tense_and_suffix(verb)
        actual_tense = _detect_tense_from_adverb(tokens)

        if not verb_tense or not matched_suffix:
            continue

        # 1. காலப் பொருத்தப் பிழை (Tense Error)
        if actual_tense and actual_tense != verb_tense:
            findings.append({
                "category": "காலப் பொருத்தப் பிழை (Tense)",
                "original": verb,
                "suggestion": f"{TENSE_LABELS[actual_tense]} வினைமுற்று",
                "reason": (
                    f"வாக்கியத்தில் உள்ள காலச் சொல்லின்படி இது "
                    f"'{TENSE_LABELS[actual_tense]}' ஆக இருக்க வேண்டும்; "
                    f"ஆனால் '{verb}' என்பது '{TENSE_LABELS[verb_tense]}' வடிவத்தில் உள்ளது."
                ),
            })

        # 2. எழுவாய் – பயனிலை இயைபுப் பிழை + தானியங்கி வினைமுற்றுப் பரிந்துரை
        if subject:
            target_tense = actual_tense or verb_tense
            valid_endings = TENSE_ENDING_WORDS[target_tense].get(subject, [])
            if valid_endings and not any(verb.endswith(e) for e in valid_endings):
                rewritten = _rewrite_verb_suffix(verb, verb_tense, matched_suffix, subject)
                suggestion_text = rewritten if rewritten else f"{', '.join(valid_endings[:2])} என முடிய வேண்டும்"
                findings.append({
                    "category": "எழுவாய்–பயனிலை இயைபு (Agreement)",
                    "original": f"{subject} ... {verb}",
                    "suggestion": suggestion_text,
                    "reason": (
                        f"'{subject}' என்ற எழுவாய்க்கு "
                        f"'{TENSE_LABELS[target_tense]}' வினைமுற்று விகுதி பொருந்தவில்லை."
                    ),
                })

    return findings


def auto_correct_subject_verb(text: str) -> tuple[str, list[dict]]:
    """
    உரையில் உள்ள வாக்கியங்களின் எழுவாய்–பயனிலை விகுதியை மட்டும்
    பாதுகாப்பாகத் தானாகவே திருத்தித் தரும்.
    """
    findings = check_agreement_and_tense(text)
    corrected = text
    for item in findings:
        if item["category"] == "எழுவாய்–பயனிலை இயைபு (Agreement)":
            parts = item["original"].split(" ... ")
            if len(parts) == 2 and "என முடிய" not in item["suggestion"]:
                old_verb = parts[1]
                new_verb = item["suggestion"]
                corrected = corrected.replace(old_verb, new_verb, 1)
    return corrected, findings

__all__ = [
    "correct_text",
    "convert_to_official_style",
    "analyze_tamil_text",
    "normalize_tamil_text",
    "suggest_word_corrections",
    "mayangoli_correct",
]
