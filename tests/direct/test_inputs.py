import json

import pytest


KUBOTA_URL = (
    "https://www.cpsc.gov/Recalls/2025/"
    "Kubota-Tractor-Corporation-Recalls-RTV-Series-Utility-Vehicles-"
    "Due-to-Crash-Hazard"
)


def test_normalizes_product_text(contract_module):
    assert contract_module._normalize_text("  Kubota\tRTV520  ") == "Kubota RTV520"


def test_accepts_only_canonical_cpsc_recall_url(contract_module):
    assert contract_module._canonical_public_cpsc_url(KUBOTA_URL) == KUBOTA_URL


def test_derives_exact_official_recall_api_query(contract_module):
    assert contract_module._official_recall_api_url("25-249") == (
        "https://www.saferproducts.gov/RestWebServices/Recall?"
        "RecallNumber=25-249&format=Json"
    )


def test_binds_official_api_record_to_notice_number_and_publish_time(contract_module):
    record = {
        "RecallNumber": "25249",
        "URL": KUBOTA_URL,
        "RecallDate": "2025-05-01T00:00:00",
        "LastPublishDate": "2025-05-01T00:00:00",
        "Title": "Kubota recall",
        "Description": "RTV520 10004-25434",
    }
    body = json.dumps([record]).encode()
    assert json.loads(
        contract_module._parse_official_recall_payload(
            body, "25-249", KUBOTA_URL, "2026-08-25T00:00:00Z"
        )
    ) == record


@pytest.mark.parametrize(
    "field,value",
    [
        ("RecallNumber", "25250"),
        ("URL", "https://www.cpsc.gov/Recalls/2025/Other-Recall"),
        ("LastPublishDate", "2027-01-01T00:00:00"),
    ],
)
def test_rejects_api_record_with_mismatched_or_future_binding(
    contract_module, field, value
):
    record = {
        "RecallNumber": "25249",
        "URL": KUBOTA_URL,
        "RecallDate": "2025-05-01T00:00:00",
        "LastPublishDate": "2025-05-01T00:00:00",
        "Title": "Kubota recall",
        "Description": "RTV520 10004-25434",
    }
    record[field] = value
    with pytest.raises(ValueError):
        contract_module._parse_official_recall_payload(
            json.dumps([record]).encode(),
            "25-249",
            KUBOTA_URL,
            "2026-08-25T00:00:00Z",
        )


def test_rejects_api_record_that_exceeds_prompt_bound(contract_module):
    record = {
        "RecallNumber": "25249",
        "URL": KUBOTA_URL,
        "RecallDate": "2025-05-01T00:00:00",
        "LastPublishDate": "2025-05-01T00:00:00",
        "Title": "Kubota recall",
        "Description": "x" * 12001,
    }
    with pytest.raises(ValueError):
        contract_module._parse_official_recall_payload(
            json.dumps([record]).encode(),
            "25-249",
            KUBOTA_URL,
            "2026-08-25T00:00:00Z",
        )


@pytest.mark.parametrize(
    "raw",
    [
        "http://www.cpsc.gov/Recalls/2025/item",
        "https://example.com/Recalls/2025/item",
        "https://cpsc.gov/Recalls/2025/item",
        "https://user:pass@www.cpsc.gov/Recalls/2025/item",
        "https://www.cpsc.gov:8443/Recalls/2025/item",
        "https://www.cpsc.gov/Recalls/2025/item?x=1",
        "https://www.cpsc.gov/Recalls/2025/item#details",
        "https://www.cpsc.gov/recalls/2025/item",
        "https://www.cpsc.gov/Recalls/../secret",
        "https://www.cpsc.gov/Recalls/%2e%2e/secret",
        "https://www.cpsc.gov/Recalls/2025/a\\b",
    ],
)
def test_rejects_non_authoritative_or_ambiguous_url(contract_module, raw):
    with pytest.raises(contract_module.gl.vm.UserError):
        contract_module._canonical_public_cpsc_url(raw)


def test_canonicalizes_exact_product_schema(contract_module):
    raw = json.dumps(
        {
            "brand": "  Kubota ",
            "model": " RTV520 ",
            "serial_or_lot": " 12000 ",
            "manufacture_date": "",
            "extra_id": "",
        }
    )
    assert contract_module._parse_product(raw) == (
        '{"brand":"Kubota","extra_id":"","manufacture_date":"",'
        '"model":"RTV520","serial_or_lot":"12000"}'
    )


@pytest.mark.parametrize(
    "raw",
    [
        '{"brand":"Kubota","model":"","serial_or_lot":"12000",'
        '"manufacture_date":"","extra_id":""}',
        '{"brand":"","model":"RTV520","serial_or_lot":"12000",'
        '"manufacture_date":"","extra_id":""}',
        '{"brand":"Kubota","model":"RTV520"}',
        '{"brand":"Kubota","model":"RTV520","serial_or_lot":"",'
        '"manufacture_date":"","extra_id":"","extra":"x"}',
        '{"brand":"Kubota","brand":"Other","model":"RTV520",'
        '"serial_or_lot":"","manufacture_date":"","extra_id":""}',
    ],
)
def test_rejects_product_that_cannot_bind_identity(contract_module, raw):
    with pytest.raises(contract_module.gl.vm.UserError):
        contract_module._parse_product(raw)


def test_canonical_json_is_sorted_and_minified(contract_module):
    assert contract_module._canonical_json({"z": [2, 1], "a": "x"}) == '{"a":"x","z":[2,1]}'
