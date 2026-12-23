"""Read an uploaded price list (CSV or XLSX) into headers and rows of strings."""

import csv
import io
import math
import re
import zipfile
from itertools import islice

from openpyxl import load_workbook

from core.errors import APIError

MAX_FILE_BYTES = 5 * 1024 * 1024
MAX_UNPACKED_BYTES = 60 * 1024 * 1024  # an XLSX is a zip: refuse decompression bombs
MAX_ROWS = 20_000
MAX_COLUMNS = 50
MAX_PRICE = 1_000_000_000

FIELD_SYNONYMS = {
    "name": ["name", "nomi", "dori nomi", "mahsulot", "наименование", "название", "товар"],
    "price": ["price", "narx", "narxi", "sotuv narxi", "цена", "розничная цена"],
    "quantity": ["quantity", "soni", "qoldiq", "miqdor", "количество", "остаток", "кол-во"],
    "barcode": ["barcode", "shtrix-kod", "shtrix kod", "штрихкод", "штрих-код", "штрих код"],
    "code": ["code", "kod", "artikul", "код", "артикул"],
}


def _cell(value):
    if value is None:
        return ""
    if isinstance(value, float) and math.isfinite(value) and value.is_integer():
        value = int(value)  # barcodes and codes arrive as 4780000000000.0
    return str(value).strip()


def _xlsx_rows(data):
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        if sum(item.file_size for item in archive.infolist()) > MAX_UNPACKED_BYTES:
            raise APIError("file_too_large", "Fayl juda katta.")
    workbook = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    try:
        sheet = workbook.worksheets[0]
        for row in sheet.iter_rows(max_col=MAX_COLUMNS, values_only=True):
            yield [_cell(value) for value in row]
    finally:
        workbook.close()


def _csv_rows(data):
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = data.decode("cp1251")  # Excel on a Russian-language Windows
    first_line = next((line for line in text.splitlines() if line.strip()), "")
    delimiter = max(";,\t", key=first_line.count)
    for row in csv.reader(io.StringIO(text, newline=""), delimiter=delimiter):
        yield [_cell(value) for value in row[:MAX_COLUMNS]]


def read_table(upload):
    """Return (headers, [(line_number, cells), ...]); blank lines are skipped."""
    if upload.size > MAX_FILE_BYTES:
        raise APIError("file_too_large", "Fayl 5 MB dan katta.")
    suffix = upload.name.lower().rsplit(".", 1)[-1]
    if suffix not in ("csv", "xlsx"):
        raise APIError("unsupported_file", "Faqat CSV yoki XLSX fayl yuklang.")
    data = upload.read()
    try:
        source = _xlsx_rows(data) if suffix == "xlsx" else _csv_rows(data)
        numbered = ((number, row) for number, row in enumerate(source, 1) if any(row))
        rows = list(islice(numbered, MAX_ROWS + 2))
    except APIError:
        raise
    except Exception as exc:  # a broken file can fail in many ways inside the parsers
        raise APIError("unreadable_file", "Faylni o'qib bo'lmadi.") from exc
    if len(rows) < 2:
        raise APIError("empty_file", "Faylda ma'lumot yo'q.")
    if len(rows) > MAX_ROWS + 1:
        raise APIError("too_many_rows", f"Faylda {MAX_ROWS} tadan ko'p qator bor.")
    headers = rows[0][1]
    while headers and not headers[-1]:  # XLSX pads every row to MAX_COLUMNS
        headers.pop()
    return headers, rows[1:]


def column_indexes(headers, mapping):
    """Map our fields to column positions, from an explicit mapping or common header names."""
    lowered = [header.casefold() for header in headers]
    indexes = {}
    for field, synonyms in FIELD_SYNONYMS.items():
        wanted = [mapping[field].casefold()] if mapping.get(field) else synonyms
        for header in wanted:
            if header in lowered:
                indexes[field] = lowered.index(header)
                break
    missing_mapped = [f for f in mapping if f not in indexes]
    if missing_mapped or "price" not in indexes or not ({"name", "barcode"} & set(indexes)):
        raise APIError(
            "columns_unmapped",
            "Ustunlarni aniqlab bo'lmadi: narx va nom (yoki shtrix-kod) kerak.",
            details={"headers": headers},
        )
    return indexes


def parse_price(text):
    """Whole so'm from "12500", "12 500", "12500,00" or "12.500"."""
    value = "".join(text.split())
    if re.fullmatch(r"\d+([.,]\d{1,2})?", value):
        number = round(float(value.replace(",", ".")))
    elif re.fullmatch(r"\d{1,3}([.,]\d{3})+", value):
        number = int(re.sub(r"[.,]", "", value))
    else:
        return None
    return number if 0 < number < MAX_PRICE else None


def parse_quantity(text):
    """Whole packs; an opened pack does not count. None means "not a number"."""
    value = "".join(text.split()).replace(",", ".")
    if not re.fullmatch(r"\d{1,9}(\.\d+)?", value):
        return None
    return int(float(value))
