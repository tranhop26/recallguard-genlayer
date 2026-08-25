from datetime import datetime, timezone
import hashlib
import json
import re
import sys

import pytest

from .conftest import BOB


API_URL = (
    "https://www.saferproducts.gov/RestWebServices/Recall?"
    "RecallNumber=25-249&format=Json"
)
API_RECORD = {
    "RecallNumber": "25249",
    "RecallDate": "2025-05-01T00:00:00",
    "LastPublishDate": "2025-05-01T00:00:00",
    "URL": (
        "https://www.cpsc.gov/Recalls/2025/"
        "Kubota-Tractor-Corporation-Recalls-RTV-Series-Utility-Vehicles-"
        "Due-to-Crash-Hazard"
    ),
    "Title": "Kubota Tractor Corporation Recalls RTV-Series Utility Vehicles",
    "Description": (
        "Kubota RTV520 utility vehicles with last five serial numbers "
        "10004 through 25434 are recalled."
    ),
}
API_BODY = json.dumps([API_RECORD]).encode()
CANONICAL_RECORD = json.dumps(API_RECORD, separators=(",", ":"), sort_keys=True).encode()


def _context(harness, case, parent):
    retrieved_at = sys.modules["genlayer.gl"].message_raw["datetime"]
    payload = {
        "attempt_number": case["attempt_count"] + 1,
        "case_id": case["case_id"],
        "chain_id": 1,
        "contract_address": "0x" + harness.vm._contract_address.hex(),
        "domain": "recallguard:evaluation-input:v2",
        "expected_recall_number": case["expected_recall_number"],
        "parent_attempt_id": parent,
        "policy_version": case["policy_version"],
        "retrieved_at": retrieved_at,
        "source_url": case["source_url"],
        "subject_hash": case["subject_hash"],
    }
    encoded = json.dumps(payload, separators=(",", ":"), sort_keys=True)
    return retrieved_at, hashlib.sha256(encoded.encode()).hexdigest()


def _mock_result(harness, contract, case_id, statuses, risk_flags=(), summary="Bound result"):
    case = json.loads(contract.get_case(case_id))
    parent = case["latest_attempt_id"]
    retrieved_at, input_hash = _context(harness, case, parent)
    verdict = "UNRESOLVED"
    if not risk_flags and "UNKNOWN" not in statuses:
        verdict = "NOT_AFFECTED" if "OUTSIDE" in statuses else "AFFECTED"
    result = {"statuses": list(statuses)}
    harness.vm.clear_mocks()
    harness.vm.mock_web(
        re.escape(API_URL),
        {
            "method": "GET",
            "response": {
                "status": 200,
                "headers": {"content-type": b"text/plain; charset=utf-8"},
                "body": API_BODY,
            },
        },
    )
    harness.vm.mock_llm(
        r"(?s)PRODUCT-RECALL-SCOPE-ONLY.*", json.dumps(result, separators=(",", ":"))
    )


def _case(contract_harness, kubota_url, product_json):
    contract = contract_harness.deploy()
    case_id = contract.register_case(kubota_url, "25-249", product_json)
    return contract, case_id


def test_unrelated_actor_quarantines_an_affected_product(
    contract_harness, kubota_url, product_json
):
    contract, case_id = _case(contract_harness, kubota_url, product_json)
    _mock_result(
        contract_harness,
        contract,
        case_id,
        ("MATCH", "MATCH", "MATCH", "NOT_APPLICABLE", "NOT_APPLICABLE"),
    )
    contract_harness.as_sender(BOB)
    attempt_id = contract.evaluate_case(case_id)

    case = json.loads(contract.get_case(case_id))
    attempt = json.loads(contract.get_attempt(attempt_id))
    assert case["state"] == "QUARANTINED", json.dumps(attempt, sort_keys=True)
    assert case["attempt_count"] == 1
    assert case["latest_attempt_id"] == attempt_id
    assert attempt["verdict"] == "AFFECTED"
    assert attempt["trigger"] == BOB.lower()
    with pytest.raises(Exception):
        contract.evaluate_case(case_id)


def test_explicit_outside_range_releases_product(
    contract_harness, kubota_url, product_json
):
    outside = product_json.replace("12000", "99999")
    contract, case_id = _case(contract_harness, kubota_url, outside)
    _mock_result(
        contract_harness,
        contract,
        case_id,
        ("MATCH", "MATCH", "OUTSIDE", "NOT_APPLICABLE", "NOT_APPLICABLE"),
    )
    contract.evaluate_case(case_id)
    assert json.loads(contract.get_case(case_id))["state"] == "RELEASED"


def test_missing_identifier_cannot_be_called_explicitly_outside(
    contract_harness, kubota_url, product_json
):
    missing = product_json.replace("12000", "")
    contract, case_id = _case(contract_harness, kubota_url, missing)
    _mock_result(
        contract_harness,
        contract,
        case_id,
        ("MATCH", "MATCH", "OUTSIDE", "NOT_APPLICABLE", "NOT_APPLICABLE"),
    )
    attempt_id = contract.evaluate_case(case_id)
    attempt = json.loads(contract.get_attempt(attempt_id))
    assert attempt["verdict"] == "UNRESOLVED"
    assert "INSUFFICIENT_IDENTITY" in attempt["risk_flags"]
    assert json.loads(contract.get_case(case_id))["state"] == "UNRESOLVED_HOLD"


def test_contradictory_notice_semantics_never_release(
    contract_harness, kubota_url, product_json
):
    conflicting = dict(API_RECORD)
    conflicting["Description"] = (
        "Serial 12000 is included in the recall range. Serial 12000 is also "
        "explicitly excluded from the same recall range."
    )
    contract, case_id = _case(contract_harness, kubota_url, product_json)
    contract_harness.vm.mock_web(
        re.escape(API_URL),
        {
            "method": "GET",
            "response": {
                "status": 200,
                "headers": {"content-type": b"application/json"},
                "body": json.dumps([conflicting]).encode(),
            },
        },
    )
    contract_harness.vm.mock_llm(
        r"(?s)PRODUCT-RECALL-SCOPE-ONLY.*",
        '{"statuses":["MATCH","MATCH","CONTRADICTORY",'
        '"NOT_APPLICABLE","NOT_APPLICABLE"]}',
    )

    attempt_id = contract.evaluate_case(case_id)
    attempt = json.loads(contract.get_attempt(attempt_id))
    assert attempt["verdict"] == "UNRESOLVED"
    assert attempt["facts"][2]["status"] == "UNKNOWN"
    assert "CONTRADICTORY_EVIDENCE" in attempt["risk_flags"]
    assert json.loads(contract.get_case(case_id))["state"] == "UNRESOLVED_HOLD"


def test_malformed_evaluator_result_holds_then_exhausts_safely(
    contract_harness, kubota_url, product_json
):
    contract, case_id = _case(contract_harness, kubota_url, product_json)
    case = json.loads(contract.get_case(case_id))
    contract_harness.vm.mock_web(
        re.escape(API_URL),
        {
            "method": "GET",
            "response": {"status": 200, "headers": {}, "body": API_BODY},
        },
    )
    contract_harness.vm.mock_llm(r"(?s)PRODUCT-RECALL-SCOPE-ONLY.*", "not-json")
    first = contract.evaluate_case(case_id)
    assert json.loads(contract.get_case(case_id))["state"] == "UNRESOLVED_HOLD"
    assert "EVALUATION_ERROR" in json.loads(contract.get_attempt(first))["risk_flags"]

    with pytest.raises(Exception):
        contract.retry_evaluation(case_id, "f" * 64)

    contract_harness.warp("2026-08-25T00:01:00Z")
    second = contract.retry_evaluation(case_id, first)
    contract_harness.warp("2026-08-25T00:02:00Z")
    third = contract.retry_evaluation(case_id, second)
    assert third != second
    assert json.loads(contract.get_case(case_id))["state"] == "HOLD_EXHAUSTED"
    with pytest.raises(Exception):
        contract.retry_evaluation(case_id, third)


def test_unavailable_source_never_releases(contract_harness, kubota_url, product_json):
    contract, case_id = _case(contract_harness, kubota_url, product_json)
    attempt_id = contract.evaluate_case(case_id)
    attempt = json.loads(contract.get_attempt(attempt_id))
    assert attempt["verdict"] == "UNRESOLVED"
    assert "UNAVAILABLE_SOURCE" in attempt["risk_flags"]
    assert json.loads(contract.get_case(case_id))["state"] == "UNRESOLVED_HOLD"


def test_rejects_new_attempt_at_deadline(contract_harness, kubota_url, product_json):
    contract, case_id = _case(contract_harness, kubota_url, product_json)
    deadline = json.loads(contract.get_case(case_id))["evaluation_deadline"]
    timestamp = datetime.fromtimestamp(deadline, timezone.utc).isoformat().replace("+00:00", "Z")
    contract_harness.warp(timestamp)
    with pytest.raises(Exception):
        contract.evaluate_case(case_id)


def test_attempt_views_paginate_in_order(contract_harness, kubota_url, product_json):
    contract, case_id = _case(contract_harness, kubota_url, product_json)
    first = contract.evaluate_case(case_id)
    contract_harness.warp("2026-08-25T00:01:00Z")
    second = contract.retry_evaluation(case_id, first)
    assert json.loads(contract.list_attempt_ids(case_id, 0, 1)) == [first]
    assert json.loads(contract.list_attempt_ids(case_id, 1, 2)) == [second]
