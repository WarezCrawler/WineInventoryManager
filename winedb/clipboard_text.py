"""The text that the "Copy" button of a list puts on the clipboard: the rows that pass the filter, with the shown
columns, separated by tabs, so that it pastes into Excel as cells (owner, 2026-12-08)."""
import sys


def decimal_separator() -> str:
    """The decimal separator of Windows (a comma in Denmark), so Excel reads a pasted number as a number."""
    if sys.platform == "win32":
        try:
            import ctypes
            buffer = ctypes.create_unicode_buffer(8)
            if ctypes.windll.kernel32.GetLocaleInfoEx(None, 0x0E, buffer, len(buffer)):   # LOCALE_SDECIMAL
                return buffer.value or "."
        except (AttributeError, OSError):
            pass
    return "."


def _cell(value, decimal: str) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "Yes" if value else ""
    if isinstance(value, float):
        text = str(int(value)) if value.is_integer() else repr(value)
        return text.replace(".", decimal)
    # A tab or a line break would split the cell in Excel.
    return " ".join(str(value).replace("\t", " ").splitlines())


def passes_filter(row: dict, fields: list[str], terms: str | None) -> bool:
    """True if the row passes the filter of the list, as the filter of the table on screen works: the text
    appears, ignoring case, in one of the shown columns."""
    if not terms:
        return True
    terms = terms.casefold()
    return any(terms in ("" if row.get(f) is None else str(row.get(f))).casefold() for f in fields)


def rows_as_text(columns: list[dict], rows: list[dict], terms: str | None = None, decimal: str = ".") -> str:
    """The heading row and the rows that pass the filter, tab-separated, one line per row. `columns` are the
    shown columns (name, label, field); a column without values in the rows (for example an icon) is left out.
    The rows keep the order of the list as it was loaded."""
    fields = [c for c in columns if any(c["field"] in r for r in rows)] or columns
    names = [c["field"] for c in fields]
    lines = ["\t".join(_cell(c["label"], decimal) for c in fields)]
    lines += ["\t".join(_cell(r.get(f), decimal) for f in names) for r in rows if passes_filter(r, names, terms)]
    return "\r\n".join(lines) + "\r\n"
