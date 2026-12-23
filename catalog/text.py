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
