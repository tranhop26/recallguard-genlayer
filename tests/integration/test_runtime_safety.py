from urllib.request import Request, urlopen

import pytest

from .test_official_workflow import KUBOTA_URL


pytestmark = pytest.mark.integration


def test_official_cpsc_notice_is_publicly_retrievable_without_contract_claim():
    try:
        request = Request(KUBOTA_URL, method="GET", headers={"User-Agent": "RecallGuard/1.0"})
        with urlopen(request, timeout=15) as response:
            body = response.read(12001)
            assert response.status == 200
            assert b"25-249" in body
            assert b"RTV520" in body
    except OSError as error:
        pytest.skip(f"official CPSC notice is unavailable from this environment: {error}")
