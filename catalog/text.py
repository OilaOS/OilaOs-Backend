"""One spelling for medicine names, so that equal names compare equal.

Matching on the result is exact on purpose: "5 mg" and "50 mg" must never meet.
"""

import re

_APOSTROPHES = str.maketrans({c: "'" for c in "‘’ʻʼ`´"})


def normalize(value):
    text = str(value or "").casefold().translate(_APOSTROPHES).replace("ё", "е")
    text = re.sub(r"(?<=\d),(?=\d)", ".", text)  # 0,5 -> 0.5
    text = re.sub(r"№\s*", " №", text)
    text = re.sub(r"(?<=\d)(?=[^\W\d_])", " ", text)  # 500мг -> 500 мг
    text = re.sub(r"[^\w№%/+.'-]+", " ", text)
    text = re.sub(r"(?<!\d)\.|\.(?!\d)", " ", text)  # dots only inside numbers
    return " ".join(text.split())


_CYRILLIC = str.maketrans(
    {
        "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ж": "j", "з": "z",
        "и": "i", "й": "y", "к": "k", "л": "l", "м": "m", "н": "n", "о": "o", "п": "p",
        "р": "r", "с": "s", "т": "t", "у": "u", "ф": "f", "х": "x", "ц": "ts", "ч": "ch",
        "ш": "sh", "щ": "sh", "ъ": "", "ы": "i", "ь": "", "э": "e", "ю": "yu", "я": "ya",
        "ў": "o", "қ": "q", "ғ": "g", "ҳ": "h",
    }
)  # fmt: skip

# Applied in order to Latin text: spellings of the same sound meet in one form.
_SOUNDS = [
    (r"'", ""),  # o' -> o, g' -> g
    (r"ph", "f"),
    (r"th", "t"),
    (r"\bc\b", "s"),  # "vitamin C" is written with the Cyrillic С too
    (r"c(?=[eiy])", "s"),
    (r"c(?!h)", "k"),
    (r"ks", "x"),
    (r"ts", "s"),
    (r"y", "i"),
    (r"([a-z])\1+", r"\1"),  # letters only: 500 stays 500
]


def search_key(value):
    """Loose form for search and suggestions: Latin, Cyrillic and international spellings meet.

    Never use it to match price list rows, that stays on `normalize`.
    """
    text = normalize(value).translate(_CYRILLIC)
    for pattern, replacement in _SOUNDS:
        text = re.sub(pattern, replacement, text)
    return text
