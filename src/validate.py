"""Checks on extracted records. Each check returns a flag name; no flags means the record is clean."""
from src.validators import valid_cnpj


def validate(rec: dict) -> list[str]:
    flags = [f"campo_ausente:{k}" for k in ("issuer", "cnpj", "number", "date", "total") if rec.get(k) is None]
    if rec.get("cnpj") and not valid_cnpj(rec["cnpj"]):
        flags.append("cnpj_invalido")
    items = rec.get("items") or []
    if items and rec.get("total") is not None:
        if abs(sum(q * u for _, q, u in items) - rec["total"]) > 0.01:
            flags.append("total_divergente")
    return flags
