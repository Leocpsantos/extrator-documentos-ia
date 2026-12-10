import pandas as pd

from src.extract import extract
from src.validate import validate


def process(texts: dict[str, str], client=None) -> pd.DataFrame:
    rows = []
    for name, text in texts.items():
        rec, source = extract(text, client)
        flags = validate(rec)
        rows.append({"arquivo": name, "emitente": rec["issuer"], "cnpj": rec["cnpj"], "numero": rec["number"],
                     "data": rec["date"], "total": rec["total"], "itens": len(rec["items"]), "origem": source,
                     "alertas": ";".join(flags), "status": "ok" if not flags else "revisar"})
    return pd.DataFrame(rows)
