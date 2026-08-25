from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pytest
import requests
from gltest import get_contract_factory
from gltest.types import TransactionStatus


ROOT = Path(__file__).parents[2]


@dataclass(frozen=True)
class Actors:
    registrar: object
    trigger: object


@dataclass(frozen=True)
class GltestContract:
    contract: object
    actors: Actors


def _distinct_actors(default_account: object, configured_accounts: list[object]) -> list[object]:
    unique: list[object] = []
    for account in [default_account, *configured_accounts]:
        address = getattr(account, "address", None)
        if address is not None and all(getattr(item, "address", None) != address for item in unique):
            unique.append(account)
        if len(unique) == 2:
            break
    return unique


def _runtime_unavailable(error: Exception) -> bool:
    current: BaseException | None = error
    seen: set[int] = set()
    while current is not None and id(current) not in seen:
        seen.add(id(current))
        if isinstance(current, (requests.exceptions.ConnectionError, requests.exceptions.ConnectTimeout)):
            return True
        current = current.__cause__ or current.__context__
    return False


def pytest_configure(config: pytest.Config) -> None:
    config.addinivalue_line("markers", "integration: requires a running GenLayer RPC runtime")


@pytest.fixture(scope="session")
def gltest_contract(default_account, accounts) -> GltestContract:
    actors = _distinct_actors(default_account, list(accounts))
    if len(actors) < 2:
        pytest.fail("gltest must provide distinct registrar and trigger accounts")
    factory = get_contract_factory(contract_file_path=ROOT / "contracts" / "recall_guard.py")
    try:
        contract = factory.deploy(
            args=[],
            account=actors[0],
            wait_transaction_status=TransactionStatus.FINALIZED,
        )
    except Exception as error:
        if _runtime_unavailable(error):
            pytest.skip(f"GenLayer RPC endpoint is unreachable: {error}")
        raise
    return GltestContract(contract, Actors(actors[0], actors[1]))

