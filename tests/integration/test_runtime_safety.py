import json
from urllib.request import Request, urlopen

import pytest

from .test_official_workflow import KUBOTA_URL


pytestmark = pytest.mark.integration


def test_official_cpsc_api_record_is_publicly_retrievable_and_bound_to_notice():
    api_url = (
        "https://www.saferproducts.gov/RestWebServices/Recall?"
        "RecallNumber=25-249&format=Json"
    )
    try:
        request = Request(api_url, method="GET", headers={"User-Agent": "RecallGuard/1.0"})
        with urlopen(request, timeout=15) as response:
            body = response.read(48001)
            assert response.status == 200
            records = json.loads(body)
            assert len(records) == 1
            assert records[0]["RecallNumber"] == "25249"
            assert records[0]["URL"] == KUBOTA_URL
            assert "RTV520" in records[0]["Description"]
    except OSError as error:
        pytest.skip(f"official CPSC API is unavailable from this environment: {error}")
