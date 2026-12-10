"""Rule-based extraction of fields from purchase documents, with an optional LLM fallback.

Rules come first because they are free, fast and deterministic. Only documents with fields the rules
could not read (free-form messages) go to Gemini, and its answer goes through the
same validators as everything else.
"""
import json
import os
import re

from src.validators import digits, format_cnpj, parse_brl, parse_date

CNPJ_RE = re.compile(r"\b\d{2}\.?\d{3}\.?\d{3}/?\d{4}-?\d{2}\b")
DATE_RE = re.compile(r"\b(\d{2}/\d{2}/\d{4}|\d{4}-\d{2}-\d{2}|\d{2}/\d{2}/\d{2})\b")
NUMBER_RE = re.compile(r"(?:N[º°o]\.?|#|DOC)\s*:?\s*0*(\d+)", re.I)
TOTAL_RE = re.compile(r"^\s*(?:VALOR\s+)?TOTAL(?:\s+A\s+PAGAR)?\s*:?\s*R\$\s*([\d.,]+)\s*$", re.I | re.M)
ISSUER_RE = re.compile(r"^\s*(?:Emitente|Raz[ãa]o social)\s*:\s*(.+?)\s*$", re.I | re.M)
ITEM_PATTERNS = [
    (re.compile(r"^(\d+)\s*x\s+(.+?)\s*\.*\s*R\$\s*([\d.]+,\d{2})\s*$", re.I), "qty_name_unit"),
    (re.compile(r"^(.+?)\s*\|\s*(\d+)\s*\|\s*([\d.]+,\d{2})\s*$"), "name_qty_unit"),
    (re.compile(r"^(\d+)\s+UN\s+(.+?)\s+([\d.]+,\d{2})\s+([\d.]+,\d{2})\s*$", re.I), "qty_name_unit_sub"),
]
FIELDS = ["issuer", "cnpj", "number", "date", "total"]


def parse_items(text: str) -> list[tuple[str, int, float]]:
    items = []
    for line in text.splitlines():
        for rx, kind in ITEM_PATTERNS:
            m = rx.match(line.strip())
            if not m:
                continue
            if kind == "name_qty_unit":
                items.append((m.group(1), int(m.group(2)), parse_brl(m.group(3))))
            else:
                items.append((m.group(2), int(m.group(1)), parse_brl(m.group(3))))
            break
    return items


def extract_rules(text: str) -> dict:
    out = {k: None for k in FIELDS}
    m = CNPJ_RE.search(text)
    if m:
        out["cnpj"] = format_cnpj(m.group(0))
    m = NUMBER_RE.search(text)
    if m:
        out["number"] = int(m.group(1))
    m = DATE_RE.search(text)
    if m:
        d = parse_date(m.group(1))
        out["date"] = d.isoformat() if d else None
    totals = TOTAL_RE.findall(text)
    if totals:
        out["total"] = parse_brl(totals[-1])
    m = ISSUER_RE.search(text)
    if m:
        out["issuer"] = m.group(1).strip()
    else:  # receipt layout: the issuer is the line right before the CNPJ line
        lines = text.splitlines()
        for i, line in enumerate(lines):
            if CNPJ_RE.search(line) and i > 0 and not CNPJ_RE.search(lines[i - 1]):
                out["issuer"] = lines[i - 1].strip()
                break
    out["items"] = parse_items(text)
    return out


PROMPT = """Extraia os campos do documento de compra abaixo. Responda SOMENTE com JSON, com as chaves
issuer (razão social), cnpj, number (inteiro), date (AAAA-MM-DD) e total (número, ponto decimal).
Use null para o que não estiver escrito no texto. Não invente nada.

Documento:
"""


def extract_llm(text: str, client=None) -> dict | None:
    model = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
    if client is None and os.getenv("GEMINI_API_KEY"):
        from google import genai
        client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    if client is None:
        return None
    try:
        resp = client.models.generate_content(model=model, contents=PROMPT + text,
                                              config={"temperature": 0, "response_mime_type": "application/json"})
        data = json.loads(resp.text)
    except Exception:
        return None
    if not isinstance(data, dict):
        return None
    clean = {k: data.get(k) for k in FIELDS}
    # the model only fills what the text really contains: re-check CNPJ and total against the document
    if clean["cnpj"] and digits(str(clean["cnpj"])) not in digits(text):
        clean["cnpj"] = None
    if clean["cnpj"]:
        clean["cnpj"] = format_cnpj(str(clean["cnpj"]))
    try:
        if clean["total"] is not None:
            shown = f"{float(clean['total']):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
            clean["total"] = round(float(clean["total"]), 2) if shown in text else None
    except (TypeError, ValueError):
        clean["total"] = None
    return clean


def extract(text: str, client=None) -> tuple[dict, str]:
    """Returns (fields, source): 'rules', 'llm', or 'manual' when a field is still missing and no LLM answered."""
    rec = extract_rules(text)
    missing = [k for k in FIELDS if rec[k] is None]
    if not missing:
        return rec, "rules"
    llm = extract_llm(text, client)
    if llm is None:
        return rec, "manual"
    for k in missing:
        if llm.get(k) is not None:
            rec[k] = llm[k]
    return rec, "llm"
