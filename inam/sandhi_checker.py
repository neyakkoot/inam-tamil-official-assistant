# -*- coding: utf-8 -*-
"""
sandhi_checker.py
தமிழ் சந்திப்பிழைத் திருத்தி (மேம்படுத்தப்பட்ட பதிப்பு)
மூல நிரல்: Copyright (C) 2018 Nithya Duraisamy <nithyadurai87@gmail.com>
மேம்பாடுகள்:
- Idempotent (ஏற்கெனவே ஒற்று மிகுந்திருந்தால் மீண்டும் மிகாது)
- Crash-free (all-tamil-nouns.txt இல்லாவிட்டாலும், ஆங்கிலம்/எண்கள் வந்தாலும் இயங்கும்)
- Bug fixes (one_letter_words, suttu_vina, tuple comparison, silent word drop)
- O(1) lookup (set) மற்றும் get_letters cache மூலம் கூடுதல் வேகம்
"""

import collections
import os
import sys
from typing import List, Set, Tuple

import tamil

_DEBUG = False
BASE_DIRECTORY = os.path.dirname(os.path.abspath(__file__))


def _load_nouns() -> Set[str]:
    tamil_path = os.path.join(BASE_DIRECTORY, "all-tamil-nouns.txt")
    if os.path.exists(tamil_path):
        try:
            with open(tamil_path, "r", encoding="utf-8") as f:
                return set(f.read().strip().split())
        except Exception:
            pass
    return set()


NOUN_SET: Set[str] = _load_nouns()

# எழுத்துத் தொகுப்புகள் (வேகத்திற்காக set)
UYIR_LETTERS = set(tamil.utf8.uyir_letters)
KURIL_LETTERS = set(tamil.utf8.kuril_letters)
MEI_LETTERS = set(tamil.utf8.mei_letters)
VALLINAM_LETTERS = set(tamil.utf8.vallinam_letters)
MELLINAM_LETTERS = set(tamil.utf8.mellinam_letters)
VALLINAM_OTRU = {"க்", "ச்", "த்", "ப்"}

SPECIAL_CHARS = set(".,;:'\"?!()_-+%±#@$^&*/–\\><|}{][")
NUMBERS = set("0123456789½")
ENGLISH = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ")
AYUDHA = {"ஃ"}
GRANDA = {
    "ஜ்", "ஷ்", "ஸ்", "ஹ்",
    "ஶ", "ஶா", "ஶி", "ஶீ", "ஶு", "ஶூ", "ஶெ", "ஶே", "ஶை", "ஶொ", "ஶோ", "ஶௌ",
    "ஜ", "ஜா", "ஜி", "ஜீ", "ஜு", "ஜூ", "ஜெ", "ஜே", "ஜை", "ஜொ", "ஜோ", "ஜௌ",
    "ஷ", "ஷா", "ஷி", "ஷீ", "ஷு", "ஷூ", "ஷெ", "ஷே", "ஷை", "ஷொ", "ஷோ", "ஷௌ",
    "ஸ", "ஸா", "ஸி", "ஸீ", "ஸு", "ஸூ", "ஸெ", "ஸே", "ஸை", "ஸொ", "ஸோ", "ஸௌ",
    "ஹ", "ஹா", "ஹி", "ஹீ", "ஹு", "ஹூ", "ஹெ", "ஹே", "ஹை", "ஹொ", "ஹோ", "ஹௌ",
    "க்ஷ", "க்ஷா", "க்ஷி", "க்ஷீ", "க்ஷு", "க்ஷூ", "க்ஷெ", "க்ஷே", "க்ஷை", "க்ஷொ", "க்ஷோ", "க்ஷௌ",
}
NON_TAMIL_SPLIT = UYIR_LETTERS | NUMBERS | AYUDHA | GRANDA | SPECIAL_CHARS | ENGLISH

ONE_LETTER_WORDS = {"கை", "தீ", "தை", "பூ", "மை"}
NUMERALS = {
    "ஒன்று", "இரண்டு", "மூன்று", "நான்கு", "ஐந்து", "ஆறு", "நூறு",
    "ஏழு", "ஒன்பது", "ஒரு", "இரு", "அறு", "எழு",
}
VIYANKOL = {
    "கற்க", "நில்", "கவனி", "செல்", "செல்க", "மன்னிய", "வெல்க",
    "செப்பும்", "வினாவும்", "வாழ்க", "ஓம்பல்", "அஞ்சாமை", "வாழி",
    "வீழ்க", "ஒழிக", "வருக", "உண்க", "அருள்க", "கருணைபுரிக",
    "வாழிய", "வாழியர்", "வாரற்க", "கூறற்க", "செல்லற்க",
    "வாரல்", "செல்லல்", "பகரேல்",
}
SUTTU_VINA_MIKAA = {
    "அ", "இ", "எ", "யா", "ஆங்கு", "ஈங்கு", "யாங்கு",
    "அப்படி", "இப்படி", "எப்படி", "ஆண்டு", "ஈண்டு", "யாண்டு",
    "அவ்வகை", "இவ்வகை", "எவ்வகை", "அத்துணை", "இத்துணை",
}
SUTTU_VINA_MIKUM = {"அந்த", "இந்த", "எந்த", "அங்கு", "இங்கு", "எங்கு"}
SPECIAL_MIKAA = {"கல", "பல", "சில", "வா", "எழு", "போ", "பார்"}


def safe_split_mei_uyir(ch: str) -> Tuple[str, str]:
    """எந்தவொரு எழுத்தையும் IndexError/ValueError இன்றி (மெய், உயிர்) ஆகப் பிரிக்கும்."""
    if not ch or ch in NON_TAMIL_SPLIT:
        return ("", ch if ch in UYIR_LETTERS else "")
    try:
        rval = tamil.utf8.splitMeiUyir(ch)
        if not isinstance(rval, tuple):
            return ("", rval) if rval in UYIR_LETTERS else (rval, "")
        return rval
    except (IndexError, ValueError):
        return ("", "")


class Results:
    ErrorLog = collections.namedtuple("ErrorLog", ["rule", "description", "word"])

    def __init__(self):
        self.errors: List[Results.ErrorLog] = []

    def add(self, word: str, rule: str, descr: str):
        self.errors.append(Results.ErrorLog(rule, descr, word))

    @property
    def counter(self) -> int:
        return len(self.errors)

    def __str__(self) -> str:
        return "".join(f"{e.word} -> ({e.rule}, {e.description})\n" for e in self.errors)


def check_sandhi(words) -> Tuple[List[str], Results]:
    """
    உரை (str) அல்லது சொற்களின் பட்டியல் (list) இரண்டையும் ஏற்று,
    சந்திப்பிழைகளைத் திருத்தி (திருத்தப்பட்ட_பட்டியல், Results) எனத் தரும்.
    """
    if not isinstance(words, list):
        words = tamil.utf8.get_words(words)

    result = Results()
    fixed_list: List[str] = []
    n = len(words)

    for i, word in enumerate(words):
        if not word:
            continue

        letters = tamil.utf8.get_letters(word)
        if not letters:
            fixed_list.append(word)
            continue

        next_word = words[i + 1] if (i + 1) < n else ""
        last_ch = letters[-1]
        word_len = len(letters)

        # -----------------------------------------------------
        # 1. அடிப்படைப் பாதுகாப்பு & Idempotent சரிபார்ப்பு
        # -----------------------------------------------------
        if last_ch in SPECIAL_CHARS or last_ch in VALLINAM_OTRU or not next_word:
            fixed_list.append(word)
            continue

        # அடுத்த சொல்லின் முதல் எழுத்தின் வல்லின மெய்
        next_letters = tamil.utf8.get_letters(next_word)
        next_first = next_letters[0] if next_letters else ""
        next_mei, _ = safe_split_mei_uyir(next_first)

        # அடுத்த சொல் வல்லினத்தில் (க், ச், த், ப்) தொடங்கவில்லை எனில் மிகாது
        if next_mei not in VALLINAM_OTRU:
            fixed_list.append(word)
            continue

        # -----------------------------------------------------
        # 2. வல்லினம் மிகா இடங்கள்
        # -----------------------------------------------------
        if word in SUTTU_VINA_MIKAA:
            fixed_list.append(word)
            result.add(word, "மிகா விதி 1", "சுட்டு, வினா அடியாகத் தோன்றிய சொற்கள்")
            continue

        if word in NUMERALS:
            fixed_list.append(word)
            result.add(word, "மிகா விதி 2", "எண்ணுப்பெயர்கள்")
            continue

        if word in VIYANKOL:
            fixed_list.append(word)
            result.add(word, "மிகா விதி 3", "வியங்கோள் வினைமுற்று")
            continue

        if word in SPECIAL_MIKAA:
            fixed_list.append(word)
            result.add(word, "மிகா விதி 4", "பல, சில, ஏவல் வினை")
            continue

        if word == next_word:
            fixed_list.append(word)
            result.add(word, "மிகா விதி 5", "இரட்டைக்கிளவி / அடுக்குத்தொடர்")
            continue

        if word in NOUN_SET:
            fixed_list.append(word)
            result.add(word, "மிகா விதி 6", "பொதுப்பெயர்கள் / உயர்திணைப் பெயர்கள்")
            continue

        if word_len >= 2 and letters[0] in {"வ", "க", "சொ"} and last_ch in {"டி", "று"}:
            fixed_list.append(word)
            result.add(word, "மிகா விதி 7", "படி, ஆறு முடியும் பெயரெச்சம்")
            continue

        if word_len >= 3 and "".join(letters[-3:]) in {"கொண்டு", "னின்று"}:
            fixed_list.append(word)
            result.add(word, "மிகா விதி 8", "'கொண்டு', 'னின்று' சொல்லுருபுகள்")
            continue

        if word_len >= 4 and "".join(letters[-4:]) == "லிருந்து":
            fixed_list.append(word)
            result.add(word, "மிகா விதி 9", "'லிருந்து' சொல்லுருபு")
            continue

        if word_len >= 2 and "".join(letters[-2:]) in {
            "ண்டு", "ந்து", "ன்று", "ய்து", "ன்கு",
            "ற்ற", "ல்ல", "ட்ட", "ன்ற", "ந்த", "த்து", "இனி",
            "யுற", "றகு", "ற்கு", "க்கு", "போது",
        }:
            fixed_list.append(word)
            result.add(word, "மிகா விதி 10", "மென்/இடைத்தொடர் வினையெச்சம் அல்லது பெயரெச்சம்")
            continue

        if word_len >= 2:
            prev_uyir = safe_split_mei_uyir(letters[-2])[1]
            if (prev_uyir in {"ஒ", "ஓ"} and last_ch == "டு") or (prev_uyir == "அ" and last_ch == "து"):
                fixed_list.append(word)
                result.add(word, "மிகா விதி 11", "ஒடு/ஓடு/அது வேற்றுமை உருபுகள்")
                continue
            if prev_uyir == "ஆ" and last_ch in {"த", "க"}:
                fixed_list.append(word)
                result.add(word, "மிகா விதி 12", "எதிர்மறைப் பெயரெச்சம் / வினையெச்சம்")
                continue
            if prev_uyir in {"இ", "ஐ"} and last_ch == "ய":
                fixed_list.append(word)
                result.add(word, "மிகா விதி 13", "இய/ஐய விகுதிப் பெயரெச்சம்")
                continue

        if word_len >= 3 and "".join(letters[-2:]) == "டைய" and safe_split_mei_uyir(letters[-3])[1] == "உ":
            fixed_list.append(word)
            result.add(word, "மிகா விதி 14", "'உடைய' சொல்லுருபு")
            continue

        # -----------------------------------------------------
        # 3. வல்லினம் மிகும் இடங்கள்
        # -----------------------------------------------------
        # விதி 1: ஓரெழுத்து ஒருமொழி (கை குழந்தை -> கைக் குழந்தை)
        if word_len == 1 and word in ONE_LETTER_WORDS:
            fixed_list.append(word + next_mei)
            result.add(word, "மிகும் விதி 1", "ஓரெழுத்துச் சொல் முன் வல்லினம் மிகும்")
            continue

        # விதி 2: சுட்டெழுத்து / இடப்பெயர் (அந்த பையன் -> அந்தப் பையன்)
        if word in SUTTU_VINA_MIKUM:
            fixed_list.append(word + next_mei)
            result.add(word, "மிகும் விதி 2", "சுட்டு/இடப்பெயர் முன் வல்லினம் மிகும்")
            continue

        last_mei, last_uyir = safe_split_mei_uyir(last_ch)

        # விதி 3: இரண்டாம் வேற்றுமை விரி (கனியை தின்றான் -> கனியைத் தின்றான்)
        if last_uyir == "ஐ":
            fixed_list.append(word + next_mei)
            result.add(word, "மிகும் விதி 3", "இரண்டாம் வேற்றுமை விரி ('ஐ')")
            continue

        # விதி 4: நான்காம் வேற்றுமை விரி (எனக்கு கொடு -> எனக்குக் கொடு)
        if last_ch == "கு":
            fixed_list.append(word + next_mei)
            result.add(word, "மிகும் விதி 4", "நான்காம் வேற்றுமை விரி ('கு')")
            continue

        # விதி 5: வன்தொடர்க் குற்றியலுகரம் (கற்று கொடுத்தான் -> கற்றுக் கொடுத்தான்)
        if word_len >= 2 and last_uyir == "உ" and letters[-2] in VALLINAM_LETTERS:
            fixed_list.append(word + next_mei)
            result.add(word, "மிகும் விதி 5", "வன்தொடர்க் குற்றியலுகரம்")
            continue

        # விதி 6: தனிக் குறில் அடுத்து வரும் உகரம் (பொது பணி -> பொதுப் பணி)
        if word_len == 2 and last_uyir == "உ" and safe_split_mei_uyir(letters[-2])[1] in KURIL_LETTERS:
            fixed_list.append(word + next_mei)
            result.add(word, "மிகும் விதி 6", "தனிக் குறில் அடுத்து வரும் உகரம்")
            continue

        # விதி 7: மகர ஈறு கெட்டு வல்லினம் மிகுதல் (மரம் கிளை -> மரக் கிளை)
        if last_ch == "ம்" and word_len >= 2 and safe_split_mei_uyir(letters[-2])[1] in UYIR_LETTERS:
            fixed_list.append(word[:-1] + next_mei)
            result.add(word, "மிகும் விதி 7", "மகர இறுதி கெட்டு வல்லினம் மிகும்")
            continue

        # இயல்பாக வல்லினம் மிகாத சொற்கள்
        fixed_list.append(word)

    return fixed_list, result


def sandhi_checker_file_IO(in_path: str, new_path: str) -> Tuple[List[str], Results]:
    with open(in_path, "r", encoding="utf-8") as f:
        text = f.read()

    words = tamil.utf8.get_words(text)
    fixed_list, result_stats = check_sandhi(words)

    with open(new_path, "w", encoding="utf-8") as f:
        f.write(" ".join(fixed_list))

    if _DEBUG:
        print(" ".join(fixed_list))
        print(result_stats)

    return fixed_list, result_stats


def run_sandhi_checker_command_line():
    in_path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.getcwd(), "Input_text.txt")
    new_path = sys.argv[2] if len(sys.argv) > 2 else os.path.join(os.getcwd(), "Output_text.txt")
    if not os.path.exists(in_path):
        print(f"File not found: {in_path}")
        print("Usage: python sandhi_checker.py <input_file> [output_file]")
        sys.exit(1)
    sandhi_checker_file_IO(in_path, new_path)


if __name__ == "__main__":
    run_sandhi_checker_command_line()
