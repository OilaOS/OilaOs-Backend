"""Reads what a scanner returns from a medicine box: a plain barcode or a GS1 DataMatrix.

Marking codes carry the GTIN and a serial number; expiry date and batch are optional.
"""

import calendar
import re
from datetime import date

GS = "\x1d"  # ends a variable-length field
_FIXED = {"01": 14, "11": 6, "17": 6}
_VARIABLE = {"10", "21", "91", "92", "93"}


def _date(value):
    if not re.fullmatch(r"\d{6}", value):
        return None
    year, month, day = 2000 + int(value[:2]), int(value[2:4]), int(value[4:])
    try:
        return date(year, month, day or calendar.monthrange(year, month)[1])  # 00: whole month
    except ValueError:
        return None


def _fields(code):
    fields, index = {}, 0
    while index < len(code):
        if code[index] == GS:
            index += 1
            continue
        key = code[index : index + 2]
        start = index + 2
        if key in _FIXED:
            end = start + _FIXED[key]
        elif key in _VARIABLE:
            end = code.find(GS, start)
            end = len(code) if end < 0 else end
        else:
            break  # unknown field: its length cannot be guessed
        fields[key] = code[start:end]
        index = end
    return fields


def parse_code(raw):
    code = raw.strip().removeprefix("]d2").lstrip(GS)
    if re.fullmatch(r"\d{8}|\d{12,14}", code):
        return {"gtin": code, "expiry_date": None, "batch": ""}
    fields = _fields(code)
    gtin = fields.get("01", "")
    return {
        "gtin": gtin if re.fullmatch(r"\d{14}", gtin) else "",
        "expiry_date": _date(fields.get("17", "")),
        "batch": fields.get("10", "")[:20],
    }


def barcode_variants(gtin):
    """A box printed with EAN-13 is the same product as its zero-padded GTIN-14."""
    if not gtin:
        return []
    short = gtin.lstrip("0")
    return list({gtin, short, short.zfill(8), short.zfill(12), short.zfill(13), short.zfill(14)})
