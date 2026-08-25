import json

import pytest

from .conftest import ALICE, BOB


def test_registers_immutable_case_with_creator_nonce(
    contract_harness, kubota_url, product_json
):
    contract = contract_harness.deploy()
    first_id = contract.register_case(kubota_url, "25-249", product_json)
    first_bytes = contract.get_case(first_id)
    first = json.loads(first_bytes)

    assert first == {
        "attempt_count": 0,
        "case_id": first_id,
        "created_at": 1787616000,
        "creator": ALICE.lower(),
        "creator_nonce": 0,
        "evaluation_deadline": 1788220800,
        "expected_recall_number": "25-249",
        "latest_attempt_id": "",
        "policy_version": "recallguard-cpsc-v1",
        "product_json": product_json,
        "source_url": kubota_url,
        "state": "OPEN",
        "subject_hash": first["subject_hash"],
    }
    assert len(first["subject_hash"]) == 64

    second_id = contract.register_case(kubota_url, "25-249", product_json)
    assert second_id != first_id
    assert json.loads(contract.get_case(second_id))["creator_nonce"] == 1

    contract_harness.as_sender(BOB)
    assert contract.get_case(first_id) == first_bytes


def test_config_exposes_frozen_release_policy(contract_harness):
    contract = contract_harness.deploy()
    assert json.loads(contract.get_config()) == {
        "authority": "CPSC_US_V1",
        "contract_classification": "INTENTIONALLY_FROZEN",
        "evaluation_window_seconds": 604800,
        "max_attempts": 3,
        "max_page_chars": 12000,
        "policy_version": "recallguard-cpsc-v1",
        "schema_version": "recallguard-evaluation-v1",
    }


def test_lists_cases_in_creation_order_without_skips(
    contract_harness, kubota_url, product_json
):
    contract = contract_harness.deploy()
    ids = [contract.register_case(kubota_url, "25-249", product_json) for _ in range(3)]
    assert json.loads(contract.list_case_ids(0, 2)) == ids[:2]
    assert json.loads(contract.list_case_ids(2, 2)) == ids[2:]
    assert json.loads(contract.list_case_ids(3, 2)) == []


@pytest.mark.parametrize(("offset", "limit"), [(-1, 1), (0, 0), (0, 51), (1, 1)])
def test_rejects_invalid_case_pagination(
    contract_harness, kubota_url, product_json, offset, limit
):
    contract = contract_harness.deploy()
    if offset == 1:
        with pytest.raises(Exception):
            contract.list_case_ids(offset, limit)
    else:
        with pytest.raises(Exception):
            contract.list_case_ids(offset, limit)


def test_rejects_unknown_case(contract_harness):
    contract = contract_harness.deploy()
    with pytest.raises(Exception):
        contract.get_case("f" * 64)
    with pytest.raises(Exception):
        contract.get_latest_attempt_id("f" * 64)


@pytest.mark.parametrize("recall_number", ["", "25-24", "2025-249", "aa-bbb"])
def test_rejects_invalid_recall_number(
    contract_harness, kubota_url, product_json, recall_number
):
    contract = contract_harness.deploy()
    with pytest.raises(Exception):
        contract.register_case(kubota_url, recall_number, product_json)
