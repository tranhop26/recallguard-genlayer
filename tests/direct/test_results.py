import json

import pytest


FACT_IDS = ("brand", "model", "serial_or_lot", "manufacture_date", "extra_id")


def result_json(**changes):
    value = {
        "schema_version": "recallguard-evaluation-v2",
        "authority": "CPSC_US_V1",
        "source_url": "https://www.cpsc.gov/Recalls/2025/example",
        "expected_recall_number": "25-249",
        "observed_recall_number": "25-249",
        "subject_hash": "a" * 64,
        "input_hash": "b" * 64,
        "content_hash": "c" * 64,
        "retrieved_at": "2026-08-25T00:00:00Z",
        "facts": [
            {"id": "brand", "status": "MATCH", "basis": "EXACT"},
            {"id": "model", "status": "MATCH", "basis": "EXACT"},
            {"id": "serial_or_lot", "status": "MATCH", "basis": "RANGE"},
            {"id": "manufacture_date", "status": "NOT_APPLICABLE", "basis": "UNUSED"},
            {"id": "extra_id", "status": "NOT_APPLICABLE", "basis": "UNUSED"},
        ],
        "verdict": "AFFECTED",
        "confidence": 92,
        "risk_flags": [],
        "summary": "The declared model and serial are within the notice scope.",
    }
    value.update(changes)
    return json.dumps(value, separators=(",", ":"))


@pytest.mark.parametrize(
    ("statuses", "risk_flags", "want"),
    [
        (("MATCH", "MATCH"), (), "AFFECTED"),
        (("MATCH", "MATCH", "NOT_APPLICABLE"), (), "AFFECTED"),
        (("MATCH", "MATCH", "OUTSIDE"), (), "NOT_AFFECTED"),
        (("MATCH", "MATCH", "UNKNOWN"), (), "UNRESOLVED"),
        (("MATCH", "MATCH"), ("CONTRADICTORY_EVIDENCE",), "UNRESOLVED"),
        (("OUTSIDE", "MATCH"), (), "UNRESOLVED"),
        (("MATCH", "OUTSIDE"), (), "UNRESOLVED"),
    ],
)
def test_derives_only_safe_verdicts(contract_module, statuses, risk_flags, want):
    assert contract_module._derive_verdict(statuses, risk_flags) == want


def test_parser_accepts_a_complete_bound_result(contract_module):
    parsed = contract_module._parse_evaluation_result(result_json())
    assert parsed.verdict == "AFFECTED"
    assert tuple(fact.id for fact in parsed.facts) == FACT_IDS


def test_semantic_parser_accepts_only_ordered_statuses(contract_module):
    analysis = {
        "statuses": [
            "MATCH",
            "MATCH",
            "MATCH",
            "NOT_APPLICABLE",
            "NOT_APPLICABLE",
        ]
    }
    parsed = contract_module._parse_semantic_analysis(
        json.dumps(analysis, separators=(",", ":"))
    )
    assert tuple(fact.id for fact in parsed.facts) == FACT_IDS
    assert parsed.confidence == 0
    assert parsed.risk_flags == ()

    analysis["source_url"] = "https://attacker.example/"
    with pytest.raises(contract_module.gl.vm.UserError):
        contract_module._parse_semantic_analysis(
            json.dumps(analysis, separators=(",", ":"))
        )


def test_semantic_contradiction_becomes_unknown_with_risk(contract_module):
    parsed = contract_module._parse_semantic_analysis(
        json.dumps(
            {
                "statuses": [
                    "MATCH",
                    "MATCH",
                    "CONTRADICTORY",
                    "NOT_APPLICABLE",
                    "NOT_APPLICABLE",
                ]
            },
            separators=(",", ":"),
        )
    )
    assert parsed.facts[2].status == "UNKNOWN"
    assert parsed.facts[2].basis == "CONTRADICTORY_NOTICE_RULES"
    assert parsed.risk_flags == ("CONTRADICTORY_EVIDENCE",)
    assert (
        contract_module._derive_verdict(
            tuple(fact.status for fact in parsed.facts), parsed.risk_flags
        )
        == "UNRESOLVED"
    )


def test_equivalence_ignores_non_decisive_basis_wording(contract_module):
    leader = result_json()
    validator = json.loads(result_json())
    validator["facts"][2]["basis"] = "SEMANTIC_RANGE_MATCH"
    assert contract_module._semantic_equivalence(
        leader, json.dumps(validator, separators=(",", ":"))
    )


@pytest.mark.parametrize(
    "mutation",
    [
        {"confidence": True},
        {"confidence": 101},
        {"risk_flags": ["MADE_UP"]},
        {"risk_flags": ["UNAVAILABLE_SOURCE", "UNAVAILABLE_SOURCE"]},
        {"observed_recall_number": ""},
        {"subject_hash": "bad"},
        {"verdict": "NOT_AFFECTED"},
        {"facts": [{"id": "brand", "status": "MATCH", "basis": "EXACT"}]},
    ],
)
def test_parser_rejects_results_that_cannot_bind_decision(contract_module, mutation):
    with pytest.raises(contract_module.gl.vm.UserError):
        contract_module._parse_evaluation_result(result_json(**mutation))


def test_equivalence_ignores_only_non_decisive_prose_and_confidence(contract_module):
    leader = result_json()
    validator = result_json(confidence=61, summary="Same facts, different explanation.")
    assert contract_module._semantic_equivalence(leader, validator)


@pytest.mark.parametrize(
    "mutation",
    [
        {"observed_recall_number": "25-250"},
        {"content_hash": "d" * 64},
        {"retrieved_at": "2026-08-25T00:00:01Z"},
        {"subject_hash": "d" * 64},
        {"input_hash": "d" * 64},
        {"risk_flags": ["CONTRADICTORY_EVIDENCE"], "verdict": "UNRESOLVED"},
    ],
)
def test_equivalence_rejects_different_decision_fact(contract_module, mutation):
    assert not contract_module._semantic_equivalence(result_json(), result_json(**mutation))


def test_equivalence_rejects_different_serial_scope(contract_module):
    changed = json.loads(result_json())
    changed["facts"][2] = {"id": "serial_or_lot", "status": "OUTSIDE", "basis": "RANGE"}
    changed["verdict"] = "NOT_AFFECTED"
    assert not contract_module._semantic_equivalence(
        result_json(), json.dumps(changed, separators=(",", ":"))
    )
