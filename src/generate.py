"""Generates fictional purchase documents in four layouts, with a known set of injected defects.

The answer key (truth) never reaches the extractor; tests compare the two.
"""
import random
from dataclasses import dataclass, field

from src.validators import cnpj_check_digits, format_cnpj

SUPPLIERS = ["Papelaria Alfa Ltda", "Mercado Boa Compra", "Auto Peças Irmãos Silva", "Tech Cabos e Cia",
             "Distribuidora Sol Nascente", "Limpeza Total ME", "Gráfica Rápida Express", "Café & Cia Atacado"]
PRODUCTS = [("Cabo HDMI 1,5m", 25.0), ("Resma papel A4", 31.9), ("Tonel café 1kg", 48.5), ("Detergente 5L", 17.25),
            ("Pen drive 64GB", 39.9), ("Caneta azul cx 50", 42.0), ("Filtro de óleo", 28.75), ("Mouse sem fio", 59.9)]
MONTHS_PT = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro",
             "outubro", "novembro", "dezembro"]
LAYOUTS = ["nf", "recibo", "cupom", "texto"]


def brl(v: float) -> str:
    return f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def make_cnpj(rng: random.Random) -> str:
    base = "".join(str(rng.randint(0, 9)) for _ in range(8)) + "0001"
    return format_cnpj(base + cnpj_check_digits(base))


@dataclass
class Doc:
    name: str
    text: str
    truth: dict
    defects: set = field(default_factory=set)


def render(layout: str, t: dict) -> str:
    d = t["date"]
    items = t["items"]
    if layout == "nf":
        lines = [f"NOTA FISCAL DE SERVIÇO Nº {t['number']:05d}", f"Emitente: {t['issuer']}", f"CNPJ: {t['cnpj']}",
                 f"Data de emissão: {d:%d/%m/%Y}", "ITENS"]
        lines += [f"{q} x {n} ........ R$ {brl(u)}" for n, q, u in items]
        lines += [f"VALOR TOTAL: R$ {brl(t['total'])}"]
    elif layout == "recibo":
        lines = [f"RECIBO #{t['number']}", f"Razão social: {t['issuer']}", f"C.N.P.J. {t['cnpj'].translate(str.maketrans('', '', './-'))}",
                 f"Emissão: {d:%Y-%m-%d}", "Descrição | Qtd | Unitário"]
        lines += [f"{n} | {q} | {brl(u)}" for n, q, u in items]
        lines += [f"TOTAL A PAGAR  R$ {brl(t['total'])}"]
    elif layout == "cupom":
        lines = ["*** CUPOM NÃO FISCAL ***", t["issuer"], f"CNPJ {t['cnpj']}  DOC {t['number']}",
                 f"{d:%d/%m/%y} 14:32"]
        lines += [f"{q} UN {n}   {brl(u)}   {brl(q * u)}" for n, q, u in items]
        lines += [f"TOTAL R$ {brl(t['total'])}"]
    else:
        lines = [f"Oi, segue o comprovante da compra na {t['issuer']} (CNPJ {t['cnpj']}), pedido {t['number']}, "
                 f"feita no dia {d.day} de {MONTHS_PT[d.month - 1]} de {d.year}. O valor total ficou em R$ {brl(t['total'])}. "
                 "Qualquer dúvida me avise. Abraço!"]
    return "\n".join(lines) + "\n"


def generate(n: int = 40, seed: int = 7) -> list[Doc]:
    from datetime import date, timedelta
    rng = random.Random(seed)
    docs = []
    for i in range(n):
        layout = LAYOUTS[i % 4]
        items = [(nm, rng.randint(1, 5), p) for nm, p in rng.sample(PRODUCTS, 0 if layout == "texto" else rng.randint(1, 4))]
        total = round(sum(q * u for _, q, u in items), 2) if items else round(rng.uniform(40, 900), 2)
        t = {"issuer": rng.choice(SUPPLIERS), "cnpj": make_cnpj(rng), "number": rng.randint(1, 99999),
             "date": date(2026, 1, 1) + timedelta(days=rng.randint(0, 330)), "items": items, "total": total}
        defects = set()
        if i % 7 == 3:
            base12 = "".join(c for c in t["cnpj"] if c.isdigit())[:12]
            good = cnpj_check_digits(base12)
            t["cnpj_printed"] = format_cnpj(base12 + ("00" if good != "00" else "11"))
            defects.add("cnpj_invalido")
        if items and i % 5 == 2:
            t["printed_total"] = round(total + rng.choice([-1, 1]) * rng.uniform(3, 40), 2)
            defects.add("total_divergente")
        printed = dict(t)
        printed["cnpj"] = t.get("cnpj_printed", t["cnpj"])
        printed["total"] = t.get("printed_total", t["total"])
        items_p = [(nm, q, u) for nm, q, u in items]
        printed["items"] = items_p
        docs.append(Doc(name=f"doc_{i:03d}_{layout}.txt", text=render(layout, printed),
                        truth={"layout": layout, **{k: t[k] for k in ("issuer", "number", "date", "items")},
                               "cnpj": printed["cnpj"], "total": printed["total"]}, defects=defects))
    return docs
