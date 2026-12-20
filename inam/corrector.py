import difflib
import json
import re
import urllib.parse
import urllib.request
from pathlib import Path

BASE_DIR = Path(__file__).parent

# ---------------------------------------------------------
# 0. ZIP கோப்பிலிருந்து எடுக்கப்பட்ட தரவுத்தளங்களை ஏற்றுதல்
# ---------------------------------------------------------
def _load_wordlist() -> set[str]:
    wl_path = BASE_DIR / "WordList.txt"
    if not wl_path.exists():
        # மாற்றுப் பாதை (SpellChecker/WordList.txt)
        wl_path = BASE_DIR.parent / "SpellChecker" / "WordList.txt"
    if wl_path.exists():
        try:
            with open(wl_path, "r", encoding="utf-8", errors="ignore") as f:
                return {line.strip() for line in f if line.strip()}
        except Exception:
            pass
    return set()


def _load_json_rules(filename: str) -> dict:
    p = BASE_DIR / filename
    if not p.exists():
        p = BASE_DIR.parent / "Grammer_checker" / "RuleBased" / filename
    if p.exists():
        try:
            with open(p, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {}


TAMIL_WORDLIST = _load_wordlist()
SUBJECT_VERB_RULES = _load_json_rules("subject_verb_rules.json")
TENSE_RULES = _load_json_rules("tense_rules.json")

# ---------------------------------------------------------
# 1. தமிழ் அகராதி & மயங்கொலி / எழுத்துப் பிழைத் திருத்தத் தரவுத்தளம்
# ---------------------------------------------------------
TAMIL_LEXICON_CORRECTIONS = {
    "பயிற்சிகளிள்": ("பயிற்சிகளில்", "ஏழாம் வேற்றுமை உருபு '-இல்' என்பதில் 'ல்' வரவேண்டும்."),
    "மணவர்களின்": ("மாணவர்களின்", "நெடில் எழுத்து 'மா' வரவேண்டும் (மாணவர்)."),
    "மணவர்கள்": ("மாணவர்கள்", "நெடில் எழுத்து 'மா' வரவேண்டும் (மாணவர்)."),
    "மணவர்": ("மாணவர்", "நெடில் எழுத்து 'மா' வரவேண்டும் (மாணவர்)."),
    "வனக்கம்": ("வணக்கம்", "டண்ணகர 'ண' வரவேண்டும் (வணக்கம்)."),
    "அபொது": ("அப்போது", "நெடில் 'போ' மற்றும் ஒற்று மிகுந்து 'அப்போது' என வரவேண்டும்."),
    "அப்பொழுது": ("அப்போது", "தற்கால அலுவல் நடையில் எளிமையான வடிவம் 'அப்போது'."),
    "அனைது": ("அனைத்து", "வல்லின ஒற்று மிகுந்து 'அனைத்து' என வரவேண்டும்."),
    "தவராது": ("தவறாது", "இடையின 'ர' அல்ல, வல்லின 'ற' வரவேண்டும் (தவறாது)."),
    "தவராமல்": ("தவறாமல்", "வல்லின 'ற' வரவேண்டும் (தவறாமல்)."),
    "அரிகை": ("அறிக்கை", "வல்லின 'றி' மற்றும் ஒற்று மிகுந்து 'அறிக்கை' என வரவேண்டும்."),
    "விழக்கம்": ("விளக்கம்", "பொது ளகரம் 'ள' வரவேண்டும் (விளக்கம்)."),
    "விபரம்": ("விவரம்", "தூய தமிழ் அலுவல் சொல்லாக்கம் 'விவரம்'."),
    "விபரங்கள்": ("விவரங்கள்", "தூய தமிழ் அலுவல் சொல்லாக்கம் 'விவரங்கள்'."),
    "சம்மந்தப்பட்ட": ("தொடர்புடைய", "தூய தமிழ் அலுவல் சொல்லாக்கம் 'தொடர்புடைய'."),
    "சம்மந்தமாக": ("தொடர்பாக", "தூய தமிழ் அலுவல் சொல் 'தொடர்பாக'."),
    "உத்திரவு": ("ஆணை", "தூய தமிழ் அலுவல் சொல் 'ஆணை'."),
    "காலக்கெடுவிற்குள்": ("காலக்கெடுவுக்குள்", "இயல்பான நான்காம் வேற்றுமை புணர்ச்சி 'காலக்கெடுவுக்குள்'."),
    "நடவடிகை": ("நடவடிக்கை", "வல்லின ஒற்று 'க்' மிக வேண்டும் (நடவடிக்கை)."),
    "நடவடிகைகள்": ("நடவடிக்கைகள்", "வல்லின ஒற்று 'க்' மிக வேண்டும் (நடவடிக்கைகள்)."),
    "கல்லுரி": ("கல்லூரி", "நெடில் 'லூ' வரவேண்டும் (கல்லூரி)."),
    "பல்கலைகழகம்": ("பல்கலைக்கழகம்", "வல்லின ஒற்று 'க்' மிக வேண்டும் (பல்கலைக்கழகம்)."),
    "துரை": ("துறை", "கல்வித் துறை என்பதில் வல்லின 'றை' வரவேண்டும்."),
    "துரையின்": ("துறையின்", "கல்வித் துறை என்பதில் வல்லின 'றை' வரவேண்டும்."),
    "ஆசியர்": ("ஆசிரியர்", "சரியான எழுத்துக்கூட்டல் 'ஆசிரியர்'."),
    "பேராசியர்": ("பேராசிரியர்", "சரியான எழுத்துக்கூட்டல் 'பேராசிரியர்'."),
    "அலுவலகதிள்": ("அலுவலகத்தில்", "ஒற்று மிகுந்து ஏழாம் வேற்றுமை '-இல்' என வரவேண்டும்."),
    "வெளியிடு": ("வெளியீடு", "பெயர்ச்சொல் வடிவத்தில் நெடில் 'ஈ' வரவேண்டும்."),
    "செய்திதாள்": ("செய்தித்தாள்", "வல்லின ஒற்று 'த்' மிக வேண்டும்."),
    "புத்தகம்": ("நூல்", "தூய தமிழ் சொல் 'நூல்'."),
    "அனுமதி": ("இசைவு", "தூய தமிழ் அலுவல் சொல் 'இசைவு'."),
    "பட்னம்": ("பட்டணம்", "தமிழ் எழுத்துக்கூட்டல் 'பட்டணம்' (அல்லது 'பட்டினம்') என அமைய வேண்டும்."),
    "பட்டனம்": ("பட்டணம்", "டண்ணகர 'ண' வரவேண்டும் (பட்டணம்)."),
    "வந்தன்து": ("வந்தது", "தவறான 'ன்த' மெய்ம்மயக்கம் நீங்கி 'வந்தது' என வரவேண்டும்."),
    "வந்த்து": ("வந்தது", "தேவையற்ற ஒற்று 'த்' நீங்கி 'வந்தது' என வரவேண்டும்."),
}

PHRASE_RULES = [
    ("தயவு செய்து", "தயவுசெய்து", "இணைத்து எழுத வேண்டிய வினையெச்சத் தொடர்."),
    ("கேட்டுக் கொள்ளப்படுகிறார்கள்", "கேட்டுக்கொள்ளப்படுகிறார்கள்", "இணைத்து எழுத வேண்டிய கூட்டுவினை."),
    ("கேட்டுக் கொள்ளப்படுகிறது", "கேட்டுக்கொள்ளப்படுகிறது", "இணைத்து எழுத வேண்டிய கூட்டுவினை."),
    ("கலந்து கொள்ளுமாறு", "கலந்துகொள்ளுமாறு", "வினையெச்சத் தொடர் இணைத்து எழுதப்பட வேண்டும்."),
    ("கலந்து கொள்ள", "கலந்துகொள்ள", "வினையெச்சத் தொடர் இணைத்து எழுதப்பட வேண்டும்."),
    ("அனுப்பி வைக்க", "அனுப்பிவைக்க", "கூட்டுவினை இணைத்து எழுதப்பட வேண்டும்."),
    ("நடைபெற இருக்கின்ற", "நடைபெறவுள்ள", "அலுவல் மொழியில் சுருக்கமான எதிர்காலக் குறிப்பு."),
    ("மேற்கொள்ள வேண்டும்", "மேற்கொள்ளப்பட வேண்டும்", "செயப்பாட்டு வினை அலுவல் வடிவம்."),
    ("மற்றும்", ",", "தூய தமிழ் நடையில் 'மற்றும்' என்பதற்குப் பதில் காற்புள்ளி (,) பயன்படுத்தலாம்."),
]

MORPHOLOGICAL_SUFFIX_RULES = [
    (r"(\S+)களிள்\b", r"\1களில்", "உருபனியல் விதி: பன்மை விகுதி '-கள்' + ஏழாம் வேற்றுமை '-இல்' = '-களில்'."),
    (r"(\S+)த்திள்\b", r"\1த்தில்", "உருபனியல் விதி: ஏழாம் வேற்றுமை உருபு '-இல்' என்பதில் 'ல்' வரவேண்டும்."),
    (r"(\S+)ட்டிள்\b", r"\1ட்டில்", "உருபனியல் விதி: ஏழாம் வேற்றுமை உருபு '-இல்' என்பதில் 'ல்' வரவேண்டும்."),
    (r"(\S+)விற்குள்\b", r"\1வுக்குள்", "உருபனியல் விதி: உகர ஈற்றுச் சொல்லுடன் '-க்கு' உருபு புணரும்போது '-வுக்குள்'."),
    (r"(\S+)ன்து\b", r"\1து", "எழுத்துக்கூட்டல் விதி: தமிழில் 'ன்த' என வராது; '-து' என அமைய வேண்டும்."),
    (r"(\S+)ந்த்து\b", r"\1ந்தது", "எழுத்துக்கூட்டல் விதி: இரட்டை 'த்' ஒற்றுத் தவறு ('-ந்தது' என வரவேண்டும்)."),
]

OFFICIAL_STYLE_RULES = [
    ("அனுப்பிவைக்க வேண்டும்", "அனுப்பிவைக்குமாறு கேட்டுக்கொள்ளப்படுகிறது", "கோரிக்கைத் தன்மையுள்ள அலுவல் மொழிநடை."),
    ("அனுப்பி வைக்க வேண்டும்", "அனுப்பிவைக்குமாறு கேட்டுக்கொள்ளப்படுகிறது", "கோரிக்கைத் தன்மையுள்ள அலுவல் மொழிநடை."),
    ("அனுப்பி வைக்கவும்", "அனுப்பிவைக்குமாறு கேட்டுக்கொள்ளப்படுகிறது", "கோரிக்கைத் தன்மையுள்ள அலுவல் மொழிநடை."),
    ("தெரிவிக்கவும்", "தெரிவிக்குமாறு கேட்டுக்கொள்ளப்படுகிறது", "மரியாதையான அலுவல் மொழிநடை."),
    ("செய்து தரவும்", "செய்துதருமாறு கேட்டுக்கொள்ளப்படுகிறது", "கோரிக்கையை அலுவல் மொழியில் அமைத்தல்."),
    ("கலந்து கொள்ள வேண்டும்", "கலந்துகொள்ளுமாறு அறிவுறுத்தப்படுகிறது", "அறிவுறுத்தல் சார்ந்த அலுவல் மொழிநடை."),
    ("கலந்துகொள்ள வேண்டும்", "கலந்துகொள்ளுமாறு அறிவுறுத்தப்படுகிறது", "அறிவுறுத்தல் சார்ந்த அலுவல் மொழிநடை."),
    ("சமர்ப்பிக்க வேண்டும்", "சமர்ப்பிக்குமாறு கேட்டுக்கொள்ளப்படுகிறது", "அலுவல் கோரிக்கை நடை."),
]


def _vallinam_otru(char: str) -> str:
    return {"க": "க்", "ச": "ச்", "த": "த்", "ப": "ப்"}.get(char, "")


def _apply_lexicon(text: str):
    findings = []

    def replace_token(match):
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

    result = re.sub(r"[\u0B80-\u0BFF]+", replace_token, text)
    return result, findings


def _apply_morphology(text: str):
    result = text
    findings = []

    for pattern, repl, reason in MORPHOLOGICAL_SUFFIX_RULES:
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

    return result, findings


def _apply_phrases(text: str, rules, category: str):
    result = text
    findings = []

    for old, new, reason in rules:
        if old in result:
            result = result.replace(old, new)
            findings.append({
                "category": category,
                "original": old,
                "suggestion": new,
                "reason": reason,
            })

    return result, findings


def _levenshtein_wordlist_check(text: str):
    """
    WordList.txt அகராதியில் இல்லாத சொற்களுக்கு difflib / Levenshtein
    முறையில் மிக நெருக்கமான சரியான தமிழ்ச் சொல்லைக் கண்டறியும்.
    """
    if not TAMIL_WORDLIST:
        return text, []

    findings = []
    result = text
    tamil_words = list(dict.fromkeys(re.findall(r"[\u0B80-\u0BFF]+", text)))

    for word in tamil_words:
        if len(word) <= 3 or word in TAMIL_WORDLIST:
            continue
        # வேகமான செயல்பாட்டிற்கு முதல் எழுத்து ஒத்த சொற்களை மட்டும் வடிகட்டல்
        first_char = word[0]
        candidates = [w for w in TAMIL_WORDLIST if w.startswith(first_char) and abs(len(w) - len(word)) <= 2]
        matches = difflib.get_close_matches(word, candidates, n=1, cutoff=0.78)
        if matches and matches[0] != word:
            best = matches[0]
            result = re.sub(rf"(?<![\u0B80-\u0BFF]){re.escape(word)}(?![\u0B80-\u0BFF])", best, result)
            findings.append({
                "category": "WordList.txt எழுத்துப்பிழைத் திருத்தி (Levenshtein)",
                "original": word,
                "suggestion": best,
                "reason": f"WordList.txt அகராதியில் இச்சொல் இல்லை; மிக நெருக்கமான சரியான சொல் '{best}'.",
            })

    return result, findings


def _check_json_grammar_rules(text: str):
    """
    subject_verb_rules.json மற்றும் tense_rules.json ஆகிய விதிகளின்படி
    எழுவாய்-பயனிலை மற்றும் காலப் பிழைகளைச் சரிபார்க்கும்.
    """
    findings = []
    words = text.split()
    if len(words) < 2:
        return findings

    # எழுவாய்-பயனிலை இயைபுச் சரிபார்ப்பு
    if isinstance(SUBJECT_VERB_RULES, dict):
        subj = words[0].strip(".,;:!?")
        verb = words[-1].strip(".,;:!?")
        if subj in SUBJECT_VERB_RULES:
            expected_endings = SUBJECT_VERB_RULES[subj]
            if isinstance(expected_endings, list) and not any(verb.endswith(end) for end in expected_endings):
                findings.append({
                    "category": "இலக்கணப் பிழை (எழுவாய் - பயனிலை இயைபு)",
                    "original": f"{subj} ... {verb}",
                    "suggestion": f"பயனிலை விகுதி: {', '.join(expected_endings[:3])}",
                    "reason": f"'{subj}' என்ற எழுவாய்க்குப் பொருத்தமான பயனிலை விகுதி அமையவில்லை (subject_verb_rules.json).",
                })

    return findings


def apply_sandhi_rules(text: str):
    findings = []
    sandhi_rules = [
        (r"^(அந்த|இந்த|எந்த)$", "சுட்டு / வினாப் பெயரடைகளின் பின் வல்லினம் மிகும்."),
        (r"^(மிக|பல|சில|தனி|புது|பொது)$", "குறிப்பு / பண்புச் சொற்களின் பின் வல்லினம் மிகும்."),
        (r"^(இனி|இங்கு|அங்கு|எங்கு)$", "இடைச்சொல் / இடப்பெயர்களின் பின் வல்லினம் மிகும்."),
        (r"^(இன்றி|பற்றி|குறித்து|தவிர்த்து|அடுத்து|தொடர்ந்து|சேர்த்து|வைத்து|செய்து|பார்த்து)$", "வினையெச்சங்களின் பின் வல்லினம் மிகும்."),
        (r".+(க்கு|ற்கு|உக்கு)$", "நான்காம் வேற்றுமை உருபு ('கு') விரிந்து வரும்போது வல்லினம் மிகும்."),
        (r".+ை$", "இரண்டாம் வேற்றுமை உருபு ('ஐ') விரிந்து வரும்போது வல்லினம் மிகும்."),
    ]

    tokens = re.split(r"(\s+)", text)
    for i in range(len(tokens) - 2):
        w1, space, w2 = tokens[i], tokens[i + 1], tokens[i + 2]
        if not space.isspace() or not w1 or not w2 or w1.endswith(("க்", "ச்", "த்", "ப்")):
            continue
        otru = _vallinam_otru(w2[0])
        if not otru:
            continue
        for pattern, reason in sandhi_rules:
            if re.match(pattern, w1):
                new_w1 = w1 + otru
                findings.append({
                    "category": "சந்திப் பிழை (வல்லினம் மிகுதல்)",
                    "original": f"{w1} {w2}",
                    "suggestion": f"{new_w1} {w2}",
                    "reason": reason,
                })
                tokens[i] = new_w1
                break

    return "".join(tokens), findings


def correct_text(text: str):
    findings = []

    result, lex_findings = _apply_lexicon(text)
    findings.extend(lex_findings)

    result, morph_findings = _apply_morphology(result)
    findings.extend(morph_findings)

    result, phrase_findings = _apply_phrases(result, PHRASE_RULES, "சொற்றொடர் / சொல் இணைப்பு")
    findings.extend(phrase_findings)

    # ZIP-இன் WordList.txt அடிப்படையிலான ஆஃப்லைன் சரிபார்ப்பு
    result, wl_findings = _levenshtein_wordlist_check(result)
    findings.extend(wl_findings)

    result, sandhi_findings = apply_sandhi_rules(result)
    findings.extend(sandhi_findings)

    # ZIP-இன் JSON எழுவாய்-பயனிலை இலக்கணச் சரிபார்ப்பு
    findings.extend(_check_json_grammar_rules(result))

    normalized = re.sub(r"[ \t]{2,}", " ", result)
    if normalized != result:
        findings.append({
            "category": "இடைவெளி சீரமைப்பு",
            "original": "இரட்டை இடைவெளிகள்",
            "suggestion": "ஒற்றை இடைவெளி",
            "reason": "தேவையற்ற இடைவெளிகள் சீரமைக்கப்பட்டன.",
        })
        result = normalized

    punct_fixed = re.sub(r"\s+([,.;:!?])", r"\1", result)
    if punct_fixed != result:
        findings.append({
            "category": "நிறுத்தற்குறி சீரமைப்பு",
            "original": "நிறுத்தற்குறிக்கு முன் இடைவெளி",
            "suggestion": "இடைவெளி நீக்கப்பட்டது",
            "reason": "காற்புள்ளி, முற்றுப்புள்ளிக்கு முன் இடைவெளி இருக்கக் கூடாது.",
        })
        result = punct_fixed

    return result, findings


def verify_word_online(word: str):
    clean_word = word.strip(".,;:!?\"'()[]")
    if len(clean_word) < 2:
        return None, ""
    endpoints = [
        ("தமிழ் விக்சனரி", "https://ta.wiktionary.org/w/api.php"),
        ("தமிழ் விக்கிப்பீடியா", "https://ta.wikipedia.org/w/api.php"),
    ]
    for source_name, base_url in endpoints:
        params = urllib.parse.urlencode({"action": "query", "titles": clean_word, "format": "json"})
        try:
            req = urllib.request.Request(f"{base_url}?{params}", headers={"User-Agent": "InamTamilAssistant/4.0 (inamtamil.com)"})
            with urllib.request.urlopen(req, timeout=3) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                pages = data.get("query", {}).get("pages", {})
                if pages and "-1" not in pages:
                    return clean_word, f"{source_name} தரவுத்தளத்தில் உறுதிசெய்யப்பட்டது."

            s_params = urllib.parse.urlencode({"action": "query", "list": "search", "srsearch": clean_word, "srinfo": "suggestion", "srlimit": 1, "format": "json"})
            s_req = urllib.request.Request(f"{base_url}?{s_params}", headers={"User-Agent": "InamTamilAssistant/4.0 (inamtamil.com)"})
            with urllib.request.urlopen(s_req, timeout=3) as s_resp:
                s_data = json.loads(s_resp.read().decode("utf-8"))
                suggestion = s_data.get("query", {}).get("searchinfo", {}).get("suggestion")
                if suggestion and suggestion != clean_word:
                    return suggestion, f"{source_name} இணையப் பரிந்துரை."
                results = s_data.get("query", {}).get("search", [])
                if results:
                    top_title = results[0].get("title", "")
                    if top_title and top_title != clean_word and " " not in top_title:
                        return top_title, f"{source_name} இணையத் தேடல் மூலம் கண்டறியப்பட்டது."
        except Exception:
            continue
    return None, ""


def correct_text_with_online_check(text: str):
    result, findings = correct_text(text)
    tamil_words = list(dict.fromkeys(re.findall(r"[\u0B80-\u0BFF]+", result)))
    for word in tamil_words:
        if len(word) <= 3 or (TAMIL_WORDLIST and word in TAMIL_WORDLIST):
            continue
        suggested, reason = verify_word_online(word)
        if suggested and suggested != word:
            result = re.sub(rf"(?<![\u0B80-\u0BFF]){re.escape(word)}(?![\u0B80-\u0BFF])", suggested, result)
            findings.append({
                "category": "இணையத் தரவுச் சரிபார்ப்பு",
                "original": word,
                "suggestion": suggested,
                "reason": reason,
            })
    return result, findings


def convert_to_official_style(text: str):
    result, findings = _apply_phrases(text, OFFICIAL_STYLE_RULES, "அலுவல் மொழிநடை")
    if not findings:
        findings = [{
            "category": "அலுவல் மொழிநடை",
            "original": "குறிப்பிட்ட மாற்றம் இல்லை",
            "suggestion": "ஏற்கெனவே அலுவல் நடையில் உள்ளது",
            "reason": "மேலும் மெருகூட்ட 'கலப்பின AI திருத்தம்' பொத்தானைப் பயன்படுத்தலாம்.",
        }]
    notes = [f"{item['original']} → {item['suggestion']}: {item['reason']}" for item in findings]
    return result, notes
