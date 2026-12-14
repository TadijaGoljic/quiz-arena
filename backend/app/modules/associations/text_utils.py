import re

_SERBIAN_MAP = str.maketrans(
    {
        "č": "c",
        "ć": "c",
        "š": "s",
        "ž": "z",
        "đ": "dj",
        "Č": "c",
        "Ć": "c",
        "Š": "s",
        "Ž": "z",
        "Đ": "dj",
        "а": "a",
        "б": "b",
        "в": "v",
        "г": "g",
        "д": "d",
        "ђ": "dj",
        "е": "e",
        "ж": "z",
        "з": "z",
        "и": "i",
        "ј": "j",
        "к": "k",
        "л": "l",
        "љ": "lj",
        "м": "m",
        "н": "n",
        "њ": "nj",
        "о": "o",
        "п": "p",
        "р": "r",
        "с": "s",
        "т": "t",
        "ћ": "c",
        "у": "u",
        "ф": "f",
        "х": "h",
        "ц": "c",
        "ч": "c",
        "џ": "dz",
        "ш": "s",
        "А": "a",
        "Б": "b",
        "В": "v",
        "Г": "g",
        "Д": "d",
        "Ђ": "dj",
        "Е": "e",
        "Ж": "z",
        "З": "z",
        "И": "i",
        "Ј": "j",
        "К": "k",
        "Л": "l",
        "Љ": "lj",
        "М": "m",
        "Н": "n",
        "Њ": "nj",
        "О": "o",
        "П": "p",
        "Р": "r",
        "С": "s",
        "Т": "t",
        "Ћ": "c",
        "У": "u",
        "Ф": "f",
        "Х": "h",
        "Ц": "c",
        "Ч": "c",
        "Џ": "dz",
        "Ш": "s",
    }
)


def normalize_answer(value: str) -> str:
    cleaned = " ".join(value.strip().split())
    transliterated = cleaned.translate(_SERBIAN_MAP)
    alphanumeric_only = re.sub(r"[^a-zA-Z0-9\s]", "", transliterated)
    return " ".join(alphanumeric_only.lower().split())


def is_answer_match(guess: str, primary_solution: str, accepted_solutions: list[str] | None = None) -> bool:
    normalized_guess = normalize_answer(guess)
    if not normalized_guess:
        return False

    candidates = [primary_solution, *(accepted_solutions or [])]
    return any(normalize_answer(candidate) == normalized_guess for candidate in candidates)
