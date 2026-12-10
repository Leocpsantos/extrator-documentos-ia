"""Generates fictional documents, extracts them and writes data/extracao.csv and reports/relatorio.md.

To use your own documents, put .txt files in data/docs/ and run: python run.py --own
"""
import sys
from pathlib import Path

from src.generate import generate
from src.pipeline import process

ROOT = Path(__file__).parent


def main(own: bool = False):
    docs_dir = ROOT / "data" / "docs"
    docs_dir.mkdir(parents=True, exist_ok=True)
    if not own:
        for f in docs_dir.glob("*.txt"):
            f.unlink()
        for d in generate():
            (docs_dir / d.name).write_text(d.text, encoding="utf-8")
    texts = {p.name: p.read_text(encoding="utf-8") for p in sorted(docs_dir.glob("*.txt"))}
    df = process(texts)
    df.to_csv(ROOT / "data" / "extracao.csv", index=False, encoding="utf-8")
    review = df[df["status"] == "revisar"]
    lines = ["# Relatório de extração", "", f"- Documentos lidos: **{len(df)}**",
             f"- Sem alertas: **{(df['status'] == 'ok').sum()}**", f"- Para revisão: **{len(review)}**",
             f"- Lidos por regras: {(df['origem'] == 'rules').sum()}, pela IA: {(df['origem'] == 'llm').sum()}, "
             f"manual: {(df['origem'] == 'manual').sum()}", ""]
    if len(review):
        lines += ["## Para revisão", "", "| Arquivo | Alertas |", "|---|---|"]
        lines += [f"| {r.arquivo} | {r.alertas} |" for r in review.itertuples()]
    (ROOT / "reports" / "relatorio.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main(own="--own" in sys.argv)
