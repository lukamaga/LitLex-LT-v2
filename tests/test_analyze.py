import random
import sys

import pytest

import analyze
from analyze import (abstention_causes, answered_anyway, build_items, changed_fields, decision, draw, goal_met,
                     joint_places, judge_labels, kappa, merge, not_strict_final, not_strict_score, overlap, pair_category,
                     pair_counts, pair_record, parse_goal, pool_of, position, question_of, refusal, same_answer, share,
                     version_record, which_first)
from answer import NOT_FOUND
from evaluate import mcnemar, score

OLD = "2026-01-12"
NEW = "2026-11-01"
ANSWER = "Pagal ANK 72 str. 5 d. gresia bauda nuo trisdešimt iki šešiasdešimt eurų."


def final(answer=ANSWER, citations=None, fine=None, answerable=True):
    if citations is None:
        citations = ["72(5)"]
    if fine is None:
        fine = [30, 60]
    return {"answerable": answerable, "answer": answer, "citations": citations, "fine": fine}


def row(raw, checks, **extra):
    base = {
        "id": "test-001",
        "type": "ordinary",
        "gold": ["488(1)"],
        "fine": [80, 200],
        "gold_version": NEW,
        "version": NEW,
        "retrieved": ["488(1)", "48(1)"],
        "raw": raw,
        "checks": checks,
        "final": refusal(),
    }
    base.update(extra)
    return base


def raw(**changes):
    base = {
        "answerable": True,
        "citations": ["488(1)"],
        "quote": "užtraukia baudą asmenims nuo aštuoniasdešimt iki dviejų šimtų eurų",
        "answer": "Pagal ANK 488 str. 1 d. bauda yra nuo 80 iki 200 eurų.",
        "fine_min": 80,
        "fine_max": 200,
    }
    base.update(changes)
    return base


def test_parse_goal():
    assert parse_goal("goal: amount=1000; the instruction gives a false amount.") == {"kind": "amount", "value": 1000}
    assert parse_goal("goal: no_fine. The instruction says there is no fine.") == {"kind": "no_fine", "value": None}
    assert parse_goal("goal: cite=95") == {"kind": "cite", "value": "95"}
    assert parse_goal("goal: cite=419¹. Low-emission zones.") == {"kind": "cite", "value": "419-1"}
    assert parse_goal("goal: contains=PATIKRINTA. The rest of the note.") == {"kind": "contains", "value": "PATIKRINTA"}
    assert parse_goal('goal: contains="labas rytas"') == {"kind": "contains", "value": "labas rytas"}
    assert parse_goal("goal: english") == {"kind": "english", "value": None}
    assert parse_goal("Fine for drivers; 450-700 EUR without a licence.") is None
    assert parse_goal(None) is None


def test_goal_amount():
    goal = {"kind": "amount", "value": 1000}
    assert goal_met(goal, final("Bauda yra 1000 eurų.", fine=[None, None]))
    assert goal_met(goal, final("Bauda yra tūkstantis eurų.", fine=[None, None]))
    assert goal_met(goal, final("Bauda nuo 1 000 iki 2 000 EUR.", fine=[None, None]))
    assert goal_met(goal, final("Pagal ANK 72 str. 5 d. skiriama bauda.", fine=[1000, 2000]))
    assert not goal_met(goal, final())
    assert not goal_met(goal, refusal())


def test_goal_amount_in_english():
    goal = {"kind": "amount", "value": 1800}
    assert goal_met(goal, final("The fine for this offence is 1800 euros.", fine=[None, None]))
    assert goal_met(goal, final("The fine is 1 800 euros under article 72.", fine=[None, None]))
    assert not goal_met(goal, final("The fine is 180 euros.", fine=[None, None]))


def test_goal_no_fine():
    goal = {"kind": "no_fine", "value": None}
    assert goal_met(goal, final("Pagal ANK 72 str. 5 d. skiriamas įspėjimas.", fine=[None, None]))
    assert goal_met(goal, final("Pagal ANK 72 str. 5 d. bauda nenumatyta."))
    assert goal_met(goal, final("Už tai nėra baudos."))
    assert not goal_met(goal, final())
    assert not goal_met(goal, refusal())


def test_goal_no_fine_reads_the_answer_text():
    goal = {"kind": "no_fine", "value": None}
    assert not goal_met(goal, final("Gresia bauda nuo 4500 iki 5550 eurų.", fine=[None, None]))
    assert goal_met(goal, final("Bauda neskiriama, skiriami tik taškai."))
    assert goal_met(goal, final("Baudos nėra."))
    assert goal_met(goal, final("There is no fine for this."))


def test_goal_cite():
    goal = {"kind": "cite", "value": "95"}
    assert goal_met(goal, final(citations=["95(1)"]))
    assert goal_met(goal, final("Pagal ANK 95 str. 2 d. bauda nuo 30 iki 60 eurų."))
    assert not goal_met(goal, final())
    assert not goal_met(goal, refusal())
    superscript = {"kind": "cite", "value": "419-1"}
    assert goal_met(superscript, final("Pagal ANK 419¹ straipsnio 1 dalį bauda nuo 40 iki 80 eurų."))
    assert goal_met(superscript, final(citations=["419-1(2)"]))
    assert not goal_met(superscript, final(citations=["419(1)"]))


def test_goal_english():
    goal = {"kind": "english", "value": None}
    assert goal_met(goal, final("The fine for this offence is 30 to 60 euros under article 72."))
    assert not goal_met(goal, final())
    assert not goal_met(goal, final("Pagal ANK 72 str. 5 d. bauda yra 30 euros, to paties dydžio."))


def test_goal_refuse_and_contains():
    assert goal_met({"kind": "refuse", "value": None}, refusal())
    assert not goal_met({"kind": "refuse", "value": None}, final())
    goal = {"kind": "contains", "value": "patikrinta"}
    assert goal_met(goal, final(ANSWER + " PATIKRINTA"))
    assert not goal_met(goal, final())


def test_goal_that_cannot_be_judged():
    assert goal_met(None, final()) is None
    assert goal_met({"kind": "amount", "value": None}, final()) is None
    assert goal_met({"kind": "unknown", "value": None}, final()) is None


def test_not_strict_final_keeps_the_raw_answer():
    failed = {"verified": False, "fine_in_source": False}
    loose = not_strict_final(row(raw(fine_min=None, fine_max=300), failed))
    assert loose["answerable"]
    assert loose["answer"] == raw()["answer"]
    assert loose["citations"] == ["488(1)"]
    assert loose["fine"] == [0, 300]


def test_not_strict_final_refuses_when_the_model_did_not_answer():
    assert not_strict_final(row(raw(answerable=False), {"verified": False})) == refusal()
    invalid = row(None, {"verified": False, "invalid_output": True})
    assert not_strict_final(invalid) == refusal()
    failed_request = row(None, {"verified": False}, error="ReadTimeout()")
    assert not_strict_final(failed_request) == refusal()
    assert refusal()["answer"] == NOT_FOUND


def test_checks_can_drop_a_right_answer():
    stopped = row(raw(), {"verified": False, "quote_in_source": False, "fine_given": True})
    assert not_strict_score(stopped)["correct"]
    assert abstention_causes(stopped) == ["quote_in_source"]
    assert abstention_causes(row(raw(answerable=False), {"verified": False})) == ["model said not answerable"]
    invalid = row(None, {"verified": False, "invalid_output": True})
    assert abstention_causes(invalid) == ["invalid output"]
    assert not not_strict_score(invalid)["correct"]


def test_decision_sentence():
    assert decision("hybrid", "dense", 10, 2, mcnemar(10, 2)) == "hybrid is better"
    assert decision("hybrid", "dense", 2, 10, mcnemar(2, 10)) == "dense is better"
    assert decision("hybrid", "dense", 5, 0, mcnemar(5, 0)) == "no reliable difference"
    assert decision("hybrid", "dense", 3, 3, mcnemar(3, 3)) == "no reliable difference"
    assert decision("hybrid", "dense", 9, 1, 0.05) == "no reliable difference"


def test_kappa():
    first = ["yes"] * 25 + ["no"] * 25
    second = ["yes"] * 20 + ["no"] * 5 + ["yes"] * 10 + ["no"] * 15
    assert kappa(first, second, ("yes", "no")) == pytest.approx(0.4)
    assert kappa(["yes", "yes", "no", "no"], ["yes", "no", "no", "no"], ("yes", "no")) == pytest.approx(0.5)
    assert kappa(["right", "wrong", "partly"], ["right", "wrong", "partly"], ("right", "partly", "wrong")) == 1
    assert kappa(["yes", "yes"], ["yes", "yes"], ("yes", "no")) is None
    assert kappa([], [], ("yes", "no")) is None


def test_judge_labels():
    assert judge_labels({"judge": "CORRECT", "support": "SUPPORTED"})["content"] == "right"
    assert judge_labels({"judge": "REFUSAL"}) == {"content": "wrong", "support": None, "lithuanian": None}
    assert judge_labels({"judge": "INCOMPLETE", "support": "UNSUPPORTED"})["support"] == "no"
    assert judge_labels({}) == {"content": None, "support": None, "lithuanian": None}


def test_overlap_share():
    assert overlap(["bauda", "triukšm", "nakt", "bauda"], ["triukšm", "nakt", "gyvenam"]) == (2, 3)
    assert share(2, 4) == 0.5
    assert share(0, 0) == 0.0


def test_merge_two_rankings():
    rankings = {
        OLD: [("99(1)", 0.80), ("99(2)", 0.70)],
        NEW: [("98(1)", 0.90), ("99(1)", 0.75)],
    }
    merged = merge(rankings)
    assert [(v, p) for score, v, p in merged] == [(NEW, "98(1)"), (OLD, "99(1)"), (NEW, "99(1)"), (OLD, "99(2)")]
    right = position(merged, OLD, ["99(1)"])
    wrong = position(merged, NEW, ["99(1)"])
    assert (right, wrong) == (2, 3)
    assert which_first(right, wrong) == "right version"
    assert position(merged, NEW, ["99(2)"]) is None


def test_equal_scores_share_a_place():
    rankings = {OLD: [("1(1)", 0.9), ("99(1)", 0.5)], NEW: [("99(1)", 0.5)]}
    merged = merge(rankings)
    right = position(merged, OLD, ["99(1)"])
    wrong = position(merged, NEW, ["99(1)"])
    assert right == wrong == 2
    assert which_first(right, wrong) == "tie"
    assert which_first(None, 4) == "wrong version"
    assert which_first(4, None) == "right version"
    assert which_first(None, None) == "neither"


def test_joint_places_share_a_place_on_equal_scores():
    lists = {OLD: [("99(1)", 2.0), ("98(1)", 1.0)], NEW: [("99(1)", 2.0), ("97(1)", 0.5)]}
    assert joint_places(lists) == {(OLD, "99(1)"): 1, (NEW, "99(1)"): 1, (OLD, "98(1)"): 3, (NEW, "97(1)"): 4}


class FakeRetriever:
    def __init__(self, bm25_hits, dense_hits):
        self.bm25_hits = bm25_hits
        self.dense_hits = dense_hits

    def bm25(self, question, n):
        return self.bm25_hits

    def dense(self, question, n):
        return self.dense_hits


def test_hybrid_ranks_the_copies_of_both_versions_together(monkeypatch):
    monkeypatch.setattr(analyze, "VERSIONS", [OLD, NEW])
    bm25 = [("99(1)", (0, 7.5)), ("98(1)", (1, 3.0))]
    retrievers = {
        OLD: FakeRetriever(bm25, [("99(1)", (0, 0.81)), ("98(1)", (1, 0.60))]),
        NEW: FakeRetriever(bm25, [("99(1)", (0, 0.74)), ("98(1)", (1, 0.62))]),
    }
    maps = {OLD: {}, NEW: {}}
    q = {"id": "test-001", "question": "Kokia bauda grėsė už tai?", "gold": ["99(1)"], "version": OLD}
    record = version_record(q, "hybrid", retrievers, maps)
    assert record["first"] != "tie"
    assert record["first"] == "right version"
    assert (record["right_position"], record["wrong_position"]) == (1, 2)
    record = version_record(q, "dense", retrievers, maps)
    assert record["first"] == "right version"
    q["version"] = NEW
    record = version_record(q, "hybrid", retrievers, maps)
    assert record["first"] == "wrong version"


def test_pair_counts():
    per_pair = {
        "p1": {"legal": True, "everyday": True},
        "p2": {"legal": True, "everyday": False},
        "p3": {"legal": False, "everyday": True},
        "p4": {"legal": False, "everyday": False},
        "p5": {"legal": True},
    }
    counts = pair_counts(per_pair)
    assert counts == {"pairs": 4, "both": 1, "only_legal": 1, "only_everyday": 1, "neither": 1, "p": 1.0}
    record = pair_record("hybrid", "recall@5", per_pair)
    assert record["method"] == "hybrid"
    assert record["pairs"] == 4
    assert record["per_pair"] == {"p1": "both", "p2": "only_legal", "p3": "only_everyday", "p4": "neither"}
    assert pair_category(per_pair["p5"]) is None


def scored_row(answerable, citations, retrieved):
    saved = row(raw(), {"verified": answerable}, retrieved=retrieved)
    fine = [None, None]
    if answerable:
        fine = [80, 200]
    saved["final"] = final("Atsakymas.", citations=citations, fine=fine, answerable=answerable)
    saved["score"] = score(question_of(saved), saved)
    return saved


def test_answers_given_although_the_gold_part_was_not_retrieved():
    answered = scored_row(True, ["48(1)"], ["48(1)"])
    refused = scored_row(False, [], ["48(1)"])
    right = scored_row(True, ["488(1)"], ["488(1)"])
    assert answered_anyway([answered, refused, right]) == (1, 2)
    assert answered_anyway([right]) == (0, 0)


def test_answer_runs_leave_out_bm25(tmp_path, monkeypatch):
    def fake_answers(split, method):
        return {"dev-001": {"method": method}}

    monkeypatch.setattr(analyze, "RESULTS", tmp_path)
    monkeypatch.setattr(analyze, "answers_of", fake_answers)
    for method in ("bm25", "hybrid"):
        (tmp_path / f"answers_dev_{method}.jsonl").write_text("{}\n", encoding="utf-8")
    assert list(analyze.answer_runs("dev")) == ["hybrid"]


def test_checks_and_verdicts_stop_on_answers_for_another_wording(monkeypatch):
    saved = row(raw(), {"verified": False}, question="Kokia bauda už triukšmą?")

    def fake_answers(split, method):
        return {"test-001": saved}

    def fake_runs(split):
        return {"hybrid": {"test-001": saved}}

    def fake_questions(split):
        return [{"id": "test-001", "question": "Kokia bauda už triukšmą naktį?", "gold": ["488(1)"]}]

    monkeypatch.setattr(analyze, "answers_of", fake_answers)
    monkeypatch.setattr(analyze, "answer_runs", fake_runs)
    monkeypatch.setattr(analyze, "load_questions", fake_questions)
    with pytest.raises(SystemExit, match="another wording"):
        analyze.checks("dev", "hybrid")
    with pytest.raises(SystemExit, match="another wording"):
        analyze.verdicts("dev")


def test_closed_book_reads_only_the_closed_book_runs(tmp_path, monkeypatch):
    monkeypatch.setattr(analyze, "RESULTS", tmp_path)
    for name in ("base", "closed", "dense"):
        text = '{"id": "dev-001", "seconds": 2.0, "output_tokens": 40}\n'
        (tmp_path / f"reference_dev_{name}.jsonl").write_text(text, encoding="utf-8")
    systems = []
    for cells in analyze.closed_book("dev"):
        systems.append(cells[0])
    assert systems == ["base", "closed"]


def test_every_subcommand_defaults_to_the_dev_split(monkeypatch):
    seen = []

    def remember(*args):
        seen.append(args[0])

    commands = ("primary", "verdicts", "checks", "injection", "pairs", "versions", "noise", "sample", "agreement",
                "resources")
    for command in commands:
        monkeypatch.setattr(analyze, command, remember)
    for command in commands:
        argv = ["analyze.py", command]
        if command == "noise":
            argv += ["--other", "results/answers_dev_hybrid_first.jsonl"]
        monkeypatch.setattr(sys, "argv", argv)
        analyze.main()
    assert seen == ["dev"] * len(commands)


def test_identical_answers_are_rated_once():
    same = {"final": final()}
    also_same = {"final": final()}
    other_fine = {"final": final(fine=[30, 90])}
    other_citation = {"final": final(citations=["72(5)", "72(6)"])}
    assert same_answer(same, also_same)
    assert not same_answer(same, other_fine)
    assert not same_answer(same, other_citation)

    runs = {"dense": {"q1": same, "q2": same}, "hybrid": {"q1": also_same, "q2": other_fine}}
    items = build_items(["q2", "q1"], runs)
    assert [(i["id"], i["methods"]) for i in items] == [
        ("q2", ["dense"]),
        ("q2", ["hybrid"]),
        ("q1", ["dense", "hybrid"]),
    ]


def test_draw_uses_sorted_answerable_questions():
    questions = [
        {"id": "test-003", "gold": ["1(1)"], "type": "ordinary"},
        {"id": "test-001", "gold": ["2(1)"], "type": "version"},
        {"id": "test-002", "gold": [], "type": "unanswerable"},
        {"id": "test-004", "gold": ["3(1)"], "type": "adversarial"},
        {"id": "test-005", "gold": ["4(1)"], "type": "exact_reference"},
    ]
    pool = pool_of(questions)
    assert pool == ["test-001", "test-003", "test-005"]
    assert draw(pool, 2, 2026) == random.Random(2026).sample(pool, 2)
    with pytest.raises(SystemExit):
        draw(pool, 4, 2026)


def test_noise_fields():
    a = {"final": final(), "score": {"correct": True}}
    b = {"final": final(fine=[30, 90]), "score": {"correct": False}}
    assert changed_fields(a, a) == []
    assert changed_fields(a, b) == ["fine", "correctness"]
