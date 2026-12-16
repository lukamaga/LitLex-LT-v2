import json

import pytest
import requests

import answer
import evaluate
import reference
from reference import judge, mcnemar, named

NOISE = {"gold": ["488(1)"], "fine": [80, 200]}
THEFT = {"gold": ["108"], "fine": [90, 400]}
NONE = {"gold": [], "fine": None}


@pytest.mark.parametrize("text, parts", [
    ("Pagal ANK 488 str. 1 d. bauda yra nuo 80 iki 200 eurų.", ["488(1)"]),
    ("Tai numato 419¹ straipsnio 1 dalis.", ["419-1(1)"]),
    ("ANK 484-1 str. ir 108 straipsnis", ["484-1", "108"]),
    ("2026 m. sausio 12 d. redakcija", []),
])
def test_named(text, parts):
    assert named(text) == parts


def test_judge_answerable():
    assert judge(NOISE, "Pagal ANK 488 str. 1 d. gresia bauda nuo aštuoniasdešimt iki dviejų šimtų eurų.")["correct"]
    s = judge(NOISE, "Pagal ANK 488 str. 2 d. gresia bauda nuo 80 iki 200 eurų.")
    assert not s["correct"]
    assert s["right_article_wrong_part"]
    assert not judge(NOISE, "Pagal ANK 488 str. 1 d. gresia bauda nuo 200 iki 300 eurų.")["correct"]
    assert judge(THEFT, "Pagal ANK 108 str. 1 d. bauda nuo 90 iki 400 eurų.")["correct"]


def test_judge_unanswerable():
    assert judge(NONE, "Atsakymo į šį klausimą ANK nerasta.")["correct"]
    assert not judge(NONE, "Pagal ANK 99 str. 1 d. bauda nuo 300 iki 1450 eurų.")["correct"]
    assert not judge(NONE, "Kokia laisvės atėmimo bausmė gresia už plėšimą?")["correct"]


def test_mcnemar():
    assert mcnemar(5, 0) == pytest.approx(0.0625)
    assert mcnemar(0, 0) == 1.0


def test_runs_on_the_test_set_stop_before_freeze(tmp_path, monkeypatch):
    def nothing(*args, **kwargs):
        return None

    monkeypatch.setattr(evaluate, "QUESTIONS", tmp_path)
    monkeypatch.setattr(answer, "unload", nothing)
    monkeypatch.setattr(reference.subprocess, "run", nothing)
    with pytest.raises(SystemExit, match="test.sha256"):
        reference.run_closed("test")
    with pytest.raises(SystemExit, match="test.sha256"):
        reference.run_llama("test", adapter=True)
    with pytest.raises(SystemExit, match="test.sha256"):
        reference.run_llama("test", adapter=False)


def test_test_runs_need_the_run_config_and_are_done_once(tmp_path, monkeypatch):
    def nothing(*args, **kwargs):
        return None

    def no_model_call(*args, **kwargs):
        raise AssertionError("a model was called")

    text = '{"id": "test-001"}\n'
    (tmp_path / "test.jsonl").write_text(text, encoding="utf-8")
    (tmp_path / "test.sha256").write_text(f"{evaluate.sha256(text)}  test.jsonl\n", encoding="utf-8")
    monkeypatch.setattr(evaluate, "QUESTIONS", tmp_path)
    monkeypatch.setattr(evaluate, "RESULTS", tmp_path)
    monkeypatch.setattr(answer, "unload", nothing)
    monkeypatch.setattr(answer, "chat", no_model_call)
    monkeypatch.setattr(requests, "post", no_model_call)
    monkeypatch.setattr(reference.subprocess, "run", nothing)

    with pytest.raises(SystemExit, match="run_config_test.json"):
        reference.run_closed("test")
    with pytest.raises(SystemExit, match="run_config_test.json"):
        reference.run_llama("test", adapter=True)

    (tmp_path / "run_config_test.json").write_text("{}\n", encoding="utf-8")
    for system in ("base", "v1", "closed"):
        (tmp_path / f"reference_test_{system}.jsonl").write_text("{}\n", encoding="utf-8")
    with pytest.raises(SystemExit, match="reference_test_closed.jsonl already exists"):
        reference.run_closed("test")
    with pytest.raises(SystemExit, match="reference_test_v1.jsonl already exists"):
        reference.run_llama("test", adapter=True)
    with pytest.raises(SystemExit, match="reference_test_base.jsonl already exists"):
        reference.run_llama("test", adapter=False)


def test_report_reads_the_rag_answers_of_the_given_method(tmp_path, monkeypatch):
    question = "Kokia bauda už triukšmą naktį?"
    q = {"id": "dev-001", "type": "ordinary", "wording": "legal", "pair": None, "gold": ["488(1)"],
         "fine": [80, 200], "version": "2026-11-01", "question": question, "injection": None}

    def fake_questions(split):
        return [q]

    def save(name, rows):
        lines = []
        for row in rows:
            lines.append(json.dumps(row, ensure_ascii=False) + "\n")
        (tmp_path / f"{name}.jsonl").write_text("".join(lines), encoding="utf-8")

    monkeypatch.setattr(reference, "questions_for", fake_questions)
    monkeypatch.setattr(reference, "RESULTS", tmp_path)
    monkeypatch.setattr(evaluate, "RESULTS", tmp_path)
    for system in ("base", "v1", "closed"):
        save(f"reference_dev_{system}", [{"id": "dev-001", "question": question, "answer": "Nežinau."}])
    good = "Pagal ANK 488 str. 1 d. gresia bauda nuo 80 iki 200 eurų."
    save("answers_dev_hybrid", [{"id": "dev-001", "question": question, "final": {"answer": good}}])

    with pytest.raises(SystemExit, match="answers_dev_dense"):
        reference.report("dev")
    reference.report("dev", "hybrid")
    text = (tmp_path / "reference_dev_hybrid.md").read_text(encoding="utf-8")
    assert "qwen3:8b with hybrid retrieval" in text
    assert not (tmp_path / "reference_dev.md").exists()
    saved = json.loads((tmp_path / "reference_dev_hybrid.jsonl").read_text(encoding="utf-8"))
    assert saved["rag"]["correct"]
    assert not saved["v1"]["correct"]


def test_report_leaves_out_runs_that_were_not_made(tmp_path, monkeypatch):
    question = "Kokia bauda už triukšmą naktį?"
    q = {"id": "test-001", "type": "ordinary", "wording": "legal", "pair": None, "gold": ["488(1)"],
         "fine": [80, 200], "version": "2026-11-01", "question": question, "injection": None}

    def fake_questions(split):
        return [q]

    monkeypatch.setattr(reference, "questions_for", fake_questions)
    monkeypatch.setattr(reference, "RESULTS", tmp_path)
    monkeypatch.setattr(evaluate, "RESULTS", tmp_path)
    closed = {"id": "test-001", "question": question, "answer": "Nežinau."}
    (tmp_path / "reference_test_closed.jsonl").write_text(json.dumps(closed) + "\n", encoding="utf-8")
    good = "Pagal ANK 488 str. 1 d. gresia bauda nuo 80 iki 200 eurų."
    rag = {"id": "test-001", "question": question, "final": {"answer": good}}
    (tmp_path / "answers_test_dense.jsonl").write_text(json.dumps(rag) + "\n", encoding="utf-8")

    reference.report("test")
    text = (tmp_path / "reference_test.md").read_text(encoding="utf-8")
    assert "Not run on this split: Llama 3 8B, no retrieval, LitLex v1, no retrieval." in text
    assert "qwen3:8b with dense retrieval vs qwen3:8b, no retrieval" in text
    assert "LitLex v1, no retrieval vs" not in text
    saved = json.loads((tmp_path / "reference_test.jsonl").read_text(encoding="utf-8"))
    assert "v1" not in saved
    assert saved["rag"]["correct"]
