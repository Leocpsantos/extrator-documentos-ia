import json
from datetime import date

import pytest

from src.extract import extract, extract_llm
from src.generate import generate, make_cnpj
from src.pipeline import process
from src.validators import cnpj_check_digits, parse_brl, parse_date, valid_cnpj
import random


class FakeClient:
    """Stands in for Gemini: answers with what is really in the document, like a good model would."""

    def __init__(self, answer=None, fail=False):
        self.answer, self.fail, self.calls = answer, fail, 0
        self.models = self

    def generate_content(self, model, contents, config=None):
        self.calls += 1
        if self.fail:
            raise RuntimeError("api down")
        return type("R", (), {"text": json.dumps(self.answer)})()


def oracle(doc):
    t = doc.truth
    return {"issuer": t["issuer"], "cnpj": t["cnpj"], "number": t["number"], "date": t["date"].isoformat(),
            "total": t["total"]}


@pytest.fixture(scope="module", params=[7, 1, 2, 3])
def docs(request):
    return generate(seed=request.param)


def test_validators():
    assert valid_cnpj("11.222.333/0001-81")
    assert not valid_cnpj("11.222.333/0001-82")
    assert not valid_cnpj("11.111.111/1111-11")
    assert parse_brl("1.234,56") == 1234.56
    assert parse_date("05/03/2026") == date(2026, 3, 5) and parse_date("05/03/26") == date(2026, 3, 5)
    assert parse_date("2026-03-05") == date(2026, 3, 5) and parse_date("5 de março de 2026") == date(2026, 3, 5)
    assert parse_date("31/02/2026") is None


def test_generated_cnpjs_are_valid():
    rng = random.Random(0)
    assert all(valid_cnpj(make_cnpj(rng)) for _ in range(200))
    assert cnpj_check_digits("112223330001") == "81"


def test_rules_read_structured_layouts_exactly(docs):
    for d in [d for d in docs if d.truth["layout"] != "texto"]:
        rec, source = extract(d.text)
        t = d.truth
        assert source == "rules", d.name
        assert (rec["issuer"], rec["cnpj"], rec["number"], rec["date"], rec["total"]) == \
               (t["issuer"], t["cnpj"], t["number"], t["date"].isoformat(), t["total"]), d.name
        assert sorted(rec["items"]) == sorted(t["items"]), d.name


def test_flags_match_injected_defects_exactly(docs):
    df = process({d.name: d.text for d in docs}, client=None)
    for d in docs:
        row = df[df["arquivo"] == d.name].iloc[0]
        got = {a for a in row["alertas"].split(";") if a and not a.startswith("campo_ausente")}
        assert got == d.defects, d.name


def test_free_text_goes_to_llm_and_is_checked(docs):
    free = [d for d in docs if d.truth["layout"] == "texto"]
    assert free
    for d in free:
        client = FakeClient(oracle(d))
        rec, source = extract(d.text, client)
        assert source == "llm" and client.calls == 1
        assert (rec["issuer"], rec["number"], rec["date"], rec["total"]) == \
               (d.truth["issuer"], d.truth["number"], d.truth["date"].isoformat(), d.truth["total"])


def test_structured_documents_never_call_the_llm(docs):
    client = FakeClient({})
    for d in [d for d in docs if d.truth["layout"] != "texto"]:
        extract(d.text, client)
    assert client.calls == 0


def test_without_llm_free_text_is_left_for_manual_review(docs):
    d = next(d for d in docs if d.truth["layout"] == "texto")
    rec, source = extract(d.text, None)
    assert source == "manual" and rec["total"] is None
    row = process({d.name: d.text}).iloc[0]
    assert row["status"] == "revisar" and "campo_ausente:total" in row["alertas"]


def test_llm_failure_or_garbage_does_not_break(docs):
    d = next(d for d in docs if d.truth["layout"] == "texto")
    assert extract(d.text, FakeClient(fail=True))[1] == "manual"
    assert extract_llm(d.text, FakeClient(["not", "a", "dict"])) is None


def test_llm_cannot_invent_a_cnpj(docs):
    d = next(d for d in docs if d.truth["layout"] == "texto")
    ans = oracle(d)
    ans["cnpj"] = "11.222.333/0001-81"  # valid, but not in the document
    out = extract_llm(d.text, FakeClient(ans))
    assert out["cnpj"] is None


def test_llm_cannot_invent_a_total(docs):
    d = next(d for d in docs if d.truth["layout"] == "texto")
    ans = oracle(d)
    ans["total"] = ans["total"] + 123.45
    assert extract_llm(d.text, FakeClient(ans))["total"] is None
    ans["total"] = "abc"
    assert extract_llm(d.text, FakeClient(ans))["total"] is None
