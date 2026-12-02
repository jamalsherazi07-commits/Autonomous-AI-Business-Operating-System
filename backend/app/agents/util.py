"""Small helpers for pulling entities out of free-text instructions."""
import re


def amount_from(text: str) -> float | None:
    m = re.search(r"\$\s?([\d,]+(?:\.\d+)?)\s?(k\b)?", text, re.I)
    if not m:
        return None
    val = float(m.group(1).replace(",", ""))
    return val * 1000 if m.group(2) else val


def percent_from(text: str) -> float | None:
    m = re.search(r"(\d+(?:\.\d+)?)\s?%", text)
    return float(m.group(1)) if m else None


def id_from(text: str, words: tuple[str, ...] = ("invoice", "inv")) -> int | None:
    m = re.search(rf"\b(?:{'|'.join(words)})\s*#?\s*(\d+)\b", text, re.I) or re.search(r"#(\d+)\b", text)
    return int(m.group(1)) if m else None


def match_name(text: str, names: list[str]) -> str | None:
    """Longest case-insensitive full-name match, else a unique first-word match."""
    low = text.lower()
    full = [n for n in names if n.lower() in low]
    if full:
        return max(full, key=len)
    first = [n for n in names if len(n.split()[0]) >= 4 and re.search(rf"\b{re.escape(n.split()[0].lower())}\b", low)]
    return first[0] if len(set(first)) == 1 else None


def money(x: float) -> str:
    return f"${x:,.0f}"
