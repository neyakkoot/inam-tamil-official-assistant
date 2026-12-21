import re
from typing import List, Dict, Tuple, Optional

# ==============================================================================
# 1. தமிழ் உரை தூய்மைப்படுத்தல் (source: 7 & 8)
# ==============================================================================
def clean_tamil_text(text: str) -> str:
    """தமிழ் ஒருங்குறி (Unicode: U+0B80–U+0BFF) எழுத்துகளை மட்டும் வைத்துத் தூய்மைப்படுத்தும்."""
    text = re.sub(r"[^\u0B80-\u0BFF\s]", "", str(text))
    text = re.sub(r"\s+", " ", text).strip()
    return text


def tokenize_tamil_sentence(sentence: str) -> List[str]:
    """தொடரை இடைவெளி அடிப்படையில் சொற்களாகப் பிரிக்கும் (source: 6)."""
    return re.split(r"\s+", sentence.strip()) if sentence.strip() else []


# ==============================================================================
# 2. சொல்-நிலை பிழை அடையாளம் & [MASK] மாற்று (source: 6)
# ==============================================================================
def align_and_label(incorrect_sent: str, correct_sent: str) -> Tuple[List[str], List[str]]:
    """
    தவறான தொடரையும் சரியான தொடரையும் ஒப்பிட்டு
    ஒவ்வொரு சொல்லுக்கும் 'OK' அல்லது 'ERROR' எனக் குறியிடும்.
    """
    inc_tokens = tokenize_tamil_sentence(incorrect_sent)
    cor_tokens = tokenize_tamil_sentence(correct_sent)

    max_len = max(len(inc_tokens), len(cor_tokens))
    inc_tokens += ["[PAD_INC]"] * (max_len - len(inc_tokens))
    cor_tokens += ["[PAD_COR]"] * (max_len - len(cor_tokens))

    labels = []
    for i in range(max_len):
        if inc_tokens[i] == "[PAD_INC]":
            labels.append("OK")
        elif inc_tokens[i] != cor_tokens[i]:
            labels.append("ERROR")
        else:
            labels.append("OK")

    return inc_tokens, labels


# ==============================================================================
# 3. எண்-இட-பால் வழு (Subject-Verb Agreement) அடிப்படைத் தரவு (source: 6)
# ==============================================================================
AGREEMENT_PATTERNS: List[Tuple[str, str, str]] = [
    # தன்மை ஒருமை (நான்)
    (r"\bநான்\b(.*?)(வாசிக்கிறோம்|சாப்பிடுகிறோம்|விளையாடுகிறோம்|கேட்கிறோம்|எழுதுகிறோம்|செல்கிறோம்)", r"நான்\1" + "வேன் (எ.கா: வாசிக்கிறேன்)"),
    # முன்னிலை ஒருமை (நீ)
    (r"\bநீ\b(.*?)(சாப்பிடுகிறேன்|வாசிக்கிறேன்|விளையாடுகிறேன்)", r"நீ\1" + "ஆய் (எ.கா: சாப்பிடுகிறாய்)"),
    # ஆண்பால் ஒருமை (அவன்)
    (r"\bஅவன்\b(.*?)(விளையாடுகிறோம்|வாசிக்கிறோம்|எழுதுகிறோம்)", r"அவன்\1" + "ஆன் (எ.கா: விளையாடுகிறான்)"),
    # பெண்பால் ஒருமை (அவள்)
    (r"\bஅவள்\b(.*?)(எழுதுகிறார்கள்|வாசிக்கிறார்கள்|பாடுகிறார்கள்)", r"அவள்\1" + "ஆள் (எ.கா: எழுதுகிறாள்)"),
    # தன்மைப் பன்மை (நாங்கள்)
    (r"\bநாங்கள்\b(.*?)(கேட்கிறேன்|வாசிக்கிறேன்|செல்கிறேன்)", r"நாங்கள்\1" + "ஓம் (எ.கா: கேட்கிறோம்)"),
]


def check_subject_verb_agreement(sentence: str) -> List[Dict[str, str]]:
    """
    source: 6 தரவுத்தள அடிப்படையில் எழுவாய்-பயனிலை இயைபுப் பிழைகளைக் கண்டறியும்.
    """
    issues = []
    tokens = tokenize_tamil_sentence(sentence)
    if len(tokens) < 2:
        return issues

    subject = tokens[0]
    verb = tokens[-1]

    # துல்லியமான விதி அடிப்படையிலான திருத்தம்
    rules = {
        "நான்": ("ிறேன்", "கிறேன்"),
        "நாங்கள்": ("ிறோம்", "கிறோம்"),
        "நீ": ("ிறாய்", "கிறாய்"),
        "அவன்": ("ிறான்", "கிறான்"),
        "அவள்": ("ிறாள்", "கிறாள்"),
        "அவர்கள்": ("ிறார்கள்", "கிறார்கள்"),
    }

    if subject in rules:
        expected_suffix, _ = rules[subject]
        if verb.endswith(("கிறேன்", "கிறோம்", "கிறாய்", "கிறான்", "கிறாள்", "கிறார்கள்")):
            if not verb.endswith(expected_suffix):
                # அடிச்சொல்லைப் பிரித்துச் சரியான விகுதி இணைத்தல்
                stem = re.sub(r"(கிறேன்|கிறோம்|கிறாய்|கிறான்|கிறாள்|கிறார்கள்)$", "", verb)
                suggested_verb = stem + "க" + expected_suffix
                issues.append({
                    "original": verb,
                    "suggested": suggested_verb,
                    "rule": f"எழுவாய்-பயனிலை இயைபு ('{subject}' -> '-{expected_suffix}')"
                })
    return issues


# ==============================================================================
# 4. ஆழ்கற்றல் மாதிரிகள் (BERT / mT5 / BiLSTM) விருப்பத் தேர்வு இணைப்பு
# ==============================================================================
class OptionalDeepLearningCorrector:
    """
    transformers / tensorflow மாதிரிகள் நிறுவப்பட்டு,
    உள்ளூர் model path வழங்கப்பட்டிருந்தால் மட்டும் இயங்கும்.
    """
    def __init__(self, mt5_model_path: Optional[str] = None):
        self.mt5_model_path = mt5_model_path
        self.mt5_model = None
        self.mt5_tokenizer = None
        self._loaded = False

    def load_mt5(self) -> bool:
        if not self.mt5_model_path:
            return False
        try:
            from transformers import AutoTokenizer, AutoModelForSeq2SeqLM
            self.mt5_tokenizer = AutoTokenizer.from_pretrained(self.mt5_model_path)
            self.mt5_model = AutoModelForSeq2SeqLM.from_pretrained(self.mt5_model_path)
            self._loaded = True
            return True
        except Exception:
            return False

    def correct_with_mt5(self, sentence: str) -> Optional[str]:
        if not self._loaded and not self.load_mt5():
            return None
        try:
            prefix = "grammar correction: "
            inputs = self.mt5_tokenizer(prefix + sentence, return_tensors="pt")
            output_ids = self.mt5_model.generate(
                **inputs,
                max_length=64,
                num_beams=4,
                early_stopping=True
            )
            return self.mt5_tokenizer.decode(output_ids[0], skip_special_tokens=True)
        except Exception:
            return None
from inam.dl_engine import TamilFuzzySpellChecker

# ஒருமுறை மட்டும் அகராதியை ஏற்றி வைத்துக்கொள்ளவும் (உதா: உங்கள்现有 dictionary set அல்லது .txt கோப்புகள்)
fuzzy_checker = TamilFuzzySpellChecker(word_list=your_tamil_word_set)

# உரை திருத்தும் போது:
fuzzy_issues = fuzzy_checker.check_paragraph(text)
for item in fuzzy_issues:
    suggestions.append({
        "type": "சொல் திருத்தம் (Fuzzy / N-gram)",
        "wrong": item["word"],
        "correct": item["suggestions"][0],
        "alternatives": item["suggestions"],
    })
