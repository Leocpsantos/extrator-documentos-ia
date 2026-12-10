# Purchase Document Extractor with AI and Validation

[![tests](https://github.com/Leocpsantos/extrator-documentos-ia/actions/workflows/tests.yml/badge.svg)](https://github.com/Leocpsantos/extrator-documentos-ia/actions/workflows/tests.yml)

Turns receipts, service invoices and free-form purchase messages (plain text) into a clean table, and **flags what looks wrong** instead of trusting it. Output: [`data/extracao.csv`](data/extracao.csv) and [`reports/relatorio.md`](reports/relatorio.md) (sample, fictional data).

## How it works

1. **Rules first.** Regular expressions read three known layouts (service invoice, receipt, register ticket): issuer, CNPJ, number, date (three date formats), total and line items. Free, instant, deterministic.
2. **AI only when needed.** A document with fields the rules could not read (a free-form message) goes to Google Gemini, asked for JSON. The answer is checked against the document: a CNPJ or total the text does not contain is discarded, so the model cannot invent them.
3. **Validation on everything**, whoever read it:

| Flag | Meaning |
|---|---|
| `cnpj_invalido` | CNPJ check digits do not match |
| `total_divergente` | quantity x unit price over the items does not equal the printed total |
| `campo_ausente:<field>` | a field is still empty (no AI key, API failure, or not in the text) |

Records with any flag get `status = revisar` for a person to look at.

## How it is tested

The generator creates fictional documents and **injects known defects** (invalid CNPJs, wrong totals), keeping an answer key the extractor never sees. Tests check that the rules read every structured document exactly, that the flags equal the injected defects (no misses, no false alarms) for four random seeds, that structured documents never call the AI, and that a failing, garbage or lying AI answer cannot break the pipeline. The AI is replaced by a fake client in tests, so the **real Gemini call is not exercised in CI**. 34 tests, CI on GitHub Actions.

## Run it

```bash
git clone https://github.com/Leocpsantos/extrator-documentos-ia.git
cd extrator-documentos-ia
pip install -r requirements.txt
python -m pytest -q
python run.py              # generates 40 fictional documents and processes them
export GEMINI_API_KEY=...  # optional: lets the AI read the free-form messages
```

The sample report in the repository was generated **without** a key, so free-form messages show as manual review. For your own documents, put `.txt` files in `data/docs/` and run `python run.py --own`.

## Limits

- Text only. PDFs and photos need an OCR step first (not included).
- Rules cover the three layouts of the demo; real documents need new patterns.
- The AI answer is checked for CNPJ and total only; issuer, number and date are taken as returned.
- The line-item sum check does not run for free-form messages (no items).

## Stack

Python 3.12 · pandas · Google Gemini · pytest · GitHub Actions
