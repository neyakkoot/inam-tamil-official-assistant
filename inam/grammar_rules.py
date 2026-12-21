"""
inam/grammar_rules.py
எழுவாய் – பயனிலை இயைபு (Subject-Verb Agreement) &
காலம் – வினைமுற்றுப் பொருத்தம் (Tense Consistency) சரிபார்ப்பான்.
(Stanza / FastText இன்றி அதிவேகமாக இயங்கும் விதிமுறைப் பகுதி)
"""

import re

TENSE_RELATED_WORDS = {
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

TENSE_ENDING_WORDS = {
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

TENSE_LABELS = {
    "past": "இறந்தகாலம்",
    "present": "நிகழ்காலம்",
    "future": "எதிர்காலம்",
}

def _detect_tense_from_adverb(tokens: list[str]) -> str | None:
    for tense, words in TENSE_RELATED_WORDS.items():
        if any(w in tokens for w in words):
            return tense
    return None

def _detect_verb_tense(verb: str) -> str | None:
    for tense, pronoun_map in TENSE_ENDING_WORDS.items():
        for endings in pronoun_map.values():
            if any(verb.endswith(end) for end in endings):
                return tense
    return None

def _find_subject_pronoun(tokens: list[str]) -> str | None:
    all_pronouns = list(TENSE_ENDING_WORDS["present"].keys())
    for tok in tokens:
        if tok in all_pronouns:
            return tok
    return None

def check_agreement_and_tense(text: str) -> list[dict]:
    """
    வாக்கியங்களைப் பிரித்து எழுவாய்–பயனிலை இயைபு மற்றும்
    காலப் பொருத்தப் பிழைகளைப் பரிந்துரைகளாகத் திருப்பித் தரும்.
    """
    findings = []
    sentences = [s.strip() for s in re.split(r"[.!?।]+", text) if s.strip()]

    for sent in sentences:
        tokens = re.findall(r"[\u0B80-\u0BFF]+", sent)
        if len(tokens) < 2:
            continue

        subject = _find_subject_pronoun(tokens)
        verb = tokens[-1]  # தமிழ் பொதுவாக SOV (வினைமுற்று இறுதியில்)
        verb_tense = _detect_verb_tense(verb)
        actual_tense = _detect_tense_from_adverb(tokens)

        if not verb_tense:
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

        # 2. எழுவாய் – பயனிலை இயைபுப் பிழை (Subject-Verb Agreement)
        if subject:
            target_tense = actual_tense or verb_tense
            valid_endings = TENSE_ENDING_WORDS[target_tense].get(subject, [])
            if valid_endings and not any(verb.endswith(e) for e in valid_endings):
                findings.append({
                    "category": "எழுவாய்–பயனிலை இயைபு (Agreement)",
                    "original": f"{subject} ... {verb}",
                    "suggestion": f"{', '.join(valid_endings[:2])} என முடிய வேண்டும்",
                    "reason": (
                        f"'{subject}' என்ற எழுவாய்க்கு "
                        f"'{TENSE_LABELS[target_tense]}' வினைமுற்று விகுதி பொருந்தவில்லை."
                    ),
                })

    return findings
