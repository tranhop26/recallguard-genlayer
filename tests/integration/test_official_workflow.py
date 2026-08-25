from __future__ import annotations

import json

import pytest
from gltest.assertions import tx_execution_failed, tx_execution_succeeded
from gltest.types import TransactionStatus


pytestmark = pytest.mark.integration

KUBOTA_URL = (
    "https://www.cpsc.gov/Recalls/2025/"
    "Kubota-Tractor-Corporation-Recalls-RTV-Series-Utility-Vehicles-"
    "Due-to-Crash-Hazard"
)
PRODUCT = (
    '{"brand":"Kubota","extra_id":"","manufacture_date":"",'
    '"model":"RTV520","serial_or_lot":"12000"}'
)


def test_official_factory_deploys_and_reads_frozen_config(gltest_contract):
    assert json.loads(gltest_contract.contract.get_config().call()) == {
        "authority": "CPSC_US_V1",
        "contract_classification": "INTENTIONALLY_FROZEN",
        "evaluation_window_seconds": 604800,
        "max_attempts": 3,
        "max_page_chars": 12000,
        "policy_version": "recallguard-cpsc-v1",
        "schema_version": "recallguard-evaluation-v1",
    }


def test_official_lifecycle_reaches_quarantine_and_rejects_replay(gltest_contract):
    contract = gltest_contract.contract
    actors = gltest_contract.actors
    assert actors.registrar.address != actors.trigger.address
    before = json.loads(contract.list_case_ids([0, 50]).call())

    create_receipt = contract.register_case([KUBOTA_URL, "25-249", PRODUCT]).transact(
        wait_transaction_status=TransactionStatus.FINALIZED
    )
    assert tx_execution_succeeded(create_receipt)
    after = json.loads(contract.list_case_ids([0, 50]).call())
    case_id = next(value for value in after if value not in before)
    assert json.loads(contract.get_case([case_id]).call())["state"] == "OPEN"

    evaluation_receipt = contract.connect(actors.trigger).evaluate_case([case_id]).transact(
        wait_transaction_status=TransactionStatus.FINALIZED
    )
    assert tx_execution_succeeded(evaluation_receipt)
    case = json.loads(contract.get_case([case_id]).call())
    attempt = json.loads(contract.get_attempt([case["latest_attempt_id"]]).call())
    assert case["state"] == "QUARANTINED"
    assert attempt["verdict"] == "AFFECTED"
    assert attempt["trigger"].lower() == actors.trigger.address.lower()
    assert attempt["source_url"] == KUBOTA_URL

    repeated = contract.connect(actors.trigger).evaluate_case([case_id]).transact(
        wait_transaction_status=TransactionStatus.FINALIZED
    )
    assert tx_execution_failed(repeated)
    assert contract.get_case([case_id]).call() == json.dumps(case, separators=(",", ":"), sort_keys=True)

