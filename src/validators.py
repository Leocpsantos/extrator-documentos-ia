"""Validators and parsers for Brazilian document fields."""
import re
from datetime import date, datetime

MONTHS = {m: i + 1 for i, m in enumerate(
    ["janeiro", "fevereiro", "março", "abril", "maio", "junho",
     "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"])}


def digits(s: str) -> str:
    return re.sub(r"\D", "", s or "")


def cnpj_check_digits(base12: str) -> str:
    """Two CNPJ check digits for the first 12 digits."""
    out = ""
    for n in (12, 13):
        nums = [int(c) for c in (base12 + out)[:n]]
        weights = ([5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2] if n == 12 else [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2])
        r = sum(a * b for a, b in zip(nums, weights)) % 11
        out += str(0 if r < 2 else 11 - r)
    return out


def valid_cnpj(value: str) -> bool:
    d = digits(value)
    if len(d) != 14 or len(set(d)) == 1:
        return False
    return d[12:] == cnpj_check_digits(d[:12])


def format_cnpj(value: str) -> str:
    d = digits(value)
    return f"{d[:2]}.{d[2:5]}.{d[5:8]}/{d[8:12]}-{d[12:]}"


def parse_brl(s: str) -> float:
    """'1.234,56' -> 1234.56"""
    return round(float(s.replace(".", "").replace(",", ".")), 2)


def parse_date(s: str) -> date | None:
    """dd/mm/yyyy, dd/mm/yy, yyyy-mm-dd or '5 de março de 2026'. None if it is not a real date."""
    s = s.strip()
    for fmt in ("%d/%m/%Y", "%d/%m/%y", "%Y-%m-%d"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            pass
    m = re.fullmatch(r"(\d{1,2}) de (\w+) de (\d{4})", s, re.I)
    if m and m.group(2).lower() in MONTHS:
        try:
            return date(int(m.group(3)), MONTHS[m.group(2).lower()], int(m.group(1)))
        except ValueError:
            return None
    return None
