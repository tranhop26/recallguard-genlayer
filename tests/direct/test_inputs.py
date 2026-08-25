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
