import re
from difflib import get_close_matches
from collections import defaultdict
from typing import List, Dict, Tuple, Optional, Set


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
def check_subject_verb_agreement(sentence: str) -> List[Dict[str, str]]:
    """
    source: 6 தரவுத்தள அடிப்படையில் எழுவாய்-பயனிலை இயைபுப் பிழைகளைக் கண்டறியும்.
    """
    issues: List[Dict[str, str]] = []
    tokens = tokenize_tamil_sentence(sentence)
    if len(tokens) < 2:
        return issues

    subject = tokens[0]
    verb = tokens[-1]

    rules = {
        "நான்": "கிறேன்",
        "நாங்கள்": "கிறோம்",
        "நீ": "கிறாய்",
        "அவன்": "கிறான்",
        "அவள்": "கிறாள்",
        "அவர்கள்": "கிறார்கள்",
    }

    suffixes = ("கிறேன்", "கிறோம்", "கிறாய்", "கிறான்", "கிறாள்", "கிறார்கள்")

    if subject in rules:
        expected_suffix = rules[subject]
        if verb.endswith(suffixes) and not verb.endswith(expected_suffix):
            stem = re.sub(r"(கிறேன்|கிறோம்|கிறாய்|கிறான்|கிறாள்|கிறார்கள்)$", "", verb)
            suggested_verb = stem + expected_suffix
            issues.append({
                "original": verb,
                "suggested": suggested_verb,
                "rule": f"எழுவாய்-பயனிலை இயைபு ('{subject}' -> '-{expected_suffix}')"
            })

    return issues


# ==============================================================================
# 4. Fuzzy Matching + Character N-gram Spell Checker (source: 9)
# ==============================================================================
class TamilFuzzySpellChecker:
    """
    source: 9-இல் உள்ள Fuzzy (difflib) மற்றும் N-gram சொல் திருத்த நுட்பம்.
    காற்புள்ளியால் பிரிக்கப்பட்ட வரிகளையும் தூய்மைப்படுத்தித் தமிழ்ச்சொற்களை மட்டும் ஏற்றும்.
    """
    def __init__(self, word_list: Optional[Set[str]] = None, n: int = 2):
        self.n = n
        self.word_list: Set[str] = set()
        self.ngram_index: Dict[str, Set[str]] = defaultdict(set)
        if word_list:
            self.add_words(word_list)

    def _generate_ngrams(self, word: str) -> List[str]:
        if len(word) < self.n:
            return [word]
        return [word[i:i + self.n] for i in range(len(word) - self.n + 1)]

    def add_words(self, words: Set[str]) -> None:
        for raw_word in words:
            for w in re.findall(r"[\u0B80-\u0BFF]+", str(raw_word)):
                if len(w) >= 2 and w not in self.word_list:
                    self.word_list.add(w)
                    for ng in self._generate_ngrams(w):
                        self.ngram_index[ng].add(w)

    def load_from_files(self, file_paths: List[str]) -> None:
        loaded_words: Set[str] = set()
        for path in file_paths:
            try:
                with open(path, "r", encoding="utf-8") as f:
                    for line in f:
                        loaded_words.add(line)
            except FileNotFoundError:
                continue
        self.add_words(loaded_words)

    def suggest(self, word: str, max_suggestions: int = 3, cutoff: float = 0.7) -> List[str]:
        word = word.strip()
        if not word or word in self.word_list:
            return []

        # 1. Fuzzy matching (difflib)
        matches = get_close_matches(word, self.word_list, n=max_suggestions, cutoff=cutoff)
        if matches:
            return matches

        # 2. N-gram scoring
        scores: Dict[str, int] = defaultdict(int)
        for ng in self._generate_ngrams(word):
            for candidate in self.ngram_index.get(ng, ()):
                scores[candidate] += 1

        if not scores:
            return []

        sorted_candidates = sorted(scores.items(), key=lambda x: x[1], reverse=True)
        return [cand for cand, _ in sorted_candidates[:max_suggestions]]

    def check_paragraph(self, paragraph: str) -> List[Dict[str, object]]:
        words = re.findall(r"[\u0B80-\u0BFF]+", paragraph)
        results: List[Dict[str, object]] = []
        for w in words:
            if w in self.word_list:
                continue
            suggestions = self.suggest(w)
            if suggestions:
                results.append({
                    "word": w,
                    "suggestions": suggestions,
                    "method": "Fuzzy/N-gram"
                })
        return results


# ==============================================================================
# 5. SymSpell + Levenshtein + Bigram Checker (source: 10–14)
# ==============================================================================
def levenshtein_distance(word1: str, word2: str) -> int:
    """இரு சொற்களுக்கு இடையிலான Levenshtein தூரத்தைக் கணக்கிடும்."""
    m, n = len(word1), len(word2)
    dp = [[0] * (n + 1) for _ in range(m + 1)]
    for i in range(m + 1):
        for j in range(n + 1):
            if i == 0:
                dp[i][j] = j
            elif j == 0:
                dp[i][j] = i
            elif word1[i - 1] == word2[j - 1]:
                dp[i][j] = dp[i - 1][j - 1]
            else:
                dp[i][j] = 1 + min(dp[i - 1][j], dp[i][j - 1], dp[i - 1][j - 1])
    return dp[m][n]


class TamilSymSpellBigramChecker:
    """
    SymSpell + Levenshtein + Bigram சூழல் சார்ந்த சொல் திருத்தி.
    symspellpy நிறுவப்பட்டிருந்தால் அதிவேகமாக இயங்கும்.
    """
    def __init__(self, word_freq: Optional[Dict[str, int]] = None, corpus: str = ""):
        self.sym_spell = None
        self.bigram_counts: Dict[Tuple[str, str], int] = defaultdict(int)
        self.total_bigrams = 0

        try:
            from symspellpy import SymSpell, Verbosity
            self._verbosity_all = Verbosity.ALL
            self.sym_spell = SymSpell(max_dictionary_edit_distance=2, prefix_length=7)
            if word_freq:
                for word, freq in word_freq.items():
                    self.sym_spell.create_dictionary_entry(word, int(freq))
        except Exception:
            self.sym_spell = None

        if corpus.strip():
            self.build_bigram_model(corpus)

    def build_bigram_model(self, text_corpus: str) -> None:
        """nltk இன்றி வேகமாகவே தமிழ்ச் சொற்களின் Bigram மாதிரியை உருவாக்கும்."""
        tokens = re.findall(r"[\u0B80-\u0BFF]+", text_corpus)
        for i in range(len(tokens) - 1):
            pair = (tokens[i], tokens[i + 1])
            self.bigram_counts[pair] += 1
            self.total_bigrams += 1

    def bigram_freq(self, prev_word: str, candidate: str) -> float:
        if self.total_bigrams == 0:
            return 0.0
        return self.bigram_counts.get((prev_word, candidate), 0) / self.total_bigrams

    def check_text(self, text: str) -> Tuple[str, List[Tuple[str, str]], Dict[str, List[str]]]:
        """Levenshtein மற்றும் Bigram அடிப்படையில் உரையைத் திருத்தும்."""
        if not text.strip() or self.sym_spell is None:
            return text, [], {}

        words = text.split()
        corrected_text: List[str] = []
        corrections: List[Tuple[str, str]] = []
        suggestions_dict: Dict[str, List[str]] = {}

        for i, word in enumerate(words):
            suggestions = self.sym_spell.lookup(word, self._verbosity_all, max_edit_distance=2)
            if suggestions:
                ranked = sorted(suggestions, key=lambda s: levenshtein_distance(word, s.term))
                corrected_word = ranked[0].term

                if i > 0 and len(ranked) > 1 and self.total_bigrams > 0:
                    prev_word = corrected_text[-1]
                    bigram_ranked = sorted(
                        [s.term for s in ranked],
                        key=lambda term: self.bigram_freq(prev_word, term),
                        reverse=True,
                    )
                    if self.bigram_freq(prev_word, bigram_ranked[0]) > 0:
                        corrected_word = bigram_ranked[0]

                corrected_text.append(corrected_word)
                if corrected_word != word:
                    corrections.append((word, corrected_word))
                    suggestions_dict[word] = [s.term for s in ranked[:3]]
            else:
                corrected_text.append(word)

        return " ".join(corrected_text), corrections, suggestions_dict


def calculate_correction_accuracy(original: str, corrected: str) -> float:
    """மாறாத சொற்களின் அடிப்படையில் துல்லிய சதவீதத்தைக் கணக்கிடும் (source: 10)."""
    orig_words = original.split()
    corr_words = corrected.split()
    if not orig_words:
        return 0.0
    same_count = sum(1 for o, c in zip(orig_words, corr_words) if o == c)
    return (same_count / len(orig_words)) * 100.0


# ==============================================================================
# 6. ஆழ்கற்றல் மாதிரிகள் (BERT / mT5 / BiLSTM) விருப்பத் தேர்வு இணைப்பு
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


__all__ = [
    "clean_tamil_text",
    "tokenize_tamil_sentence",
    "align_and_label",
    "check_subject_verb_agreement",
    "TamilFuzzySpellChecker",
    "levenshtein_distance",
    "TamilSymSpellBigramChecker",
    "calculate_correction_accuracy",
    "OptionalDeepLearningCorrector",
]


# ==============================================================================
# சோதனைப் பயன்பாடு (தனித்து இயக்கினால் மட்டும் இயங்கும்)
# ==============================================================================
if __name__ == "__main__":
    sample_dict = {"வணக்கம்", "எப்படி", "நேசிக்கிறேன்", "நான்", "புத்தகம்", "வாசிக்கிறேன்"}
    sample_freq = {w: 10 for w in sample_dict}
    sample_corpus = "நான் புத்தகம் வாசிக்கிறேன் வணக்கம் எப்படி"

    fuzzy_checker = TamilFuzzySpellChecker(word_list=sample_dict)
    sym_checker = TamilSymSpellBigramChecker(word_freq=sample_freq, corpus=sample_corpus)

    sample_text = "வணக்கம எப்படீ நான் புத்தகம் வாசிக்கிறோம்"
    print("இயைபுப் பிழைகள்:", check_subject_verb_agreement(sample_text))
    print("Fuzzy/N-gram திருத்தங்கள்:", fuzzy_checker.check_paragraph(sample_text))

    corrected, corr_list, sugg = sym_checker.check_text(sample_text)
    print("SymSpell/Bigram உரை:", corrected)
    print("துல்லிய விகிதம்:", f"{calculate_correction_accuracy(sample_text, corrected):.2f}%")
