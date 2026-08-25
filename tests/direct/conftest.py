from __future__ import annotations

from contextlib import AbstractContextManager
from pathlib import Path
import os
import sys
from typing import Any
from unittest.mock import patch

import pytest
from gltest.direct import VMContext, deploy_contract


ALICE = "0x1111111111111111111111111111111111111111"
BOB = "0x2222222222222222222222222222222222222222"
CONTRACT_PATH = Path(__file__).parents[2] / "contracts" / "recall_guard.py"


class ContractHarness:
    def __init__(self) -> None:
        self.vm = VMContext()
        self.vm.sender = bytes.fromhex(ALICE[2:])
        self.vm.warp("2026-08-25T00:00:00Z")
        self._activation: AbstractContextManager[VMContext] = self.vm.activate()
        self._activation.__enter__()
        self._deferred: list[Path] = []
        self._unlink = os.unlink
        self.contract: Any | None = None

    def _defer_unlink(self, path: str, *args: object, **kwargs: object) -> None:
        try:
            self._unlink(path, *args, **kwargs)
        except PermissionError:
            self._deferred.append(Path(path))

    def deploy(self) -> Any:
        with patch("os.unlink", side_effect=self._defer_unlink):
            self.contract = deploy_contract(CONTRACT_PATH, self.vm)
        return self.contract

    def as_sender(self, address: str) -> None:
        self.vm.sender = bytes.fromhex(address[2:])

    def warp(self, timestamp: str) -> None:
        self.vm.warp(timestamp)
        runtime = sys.modules.get("genlayer.gl")
        if runtime is not None:
            runtime.message_raw["datetime"] = timestamp

    def close(self) -> None:
        self._activation.__exit__(None, None, None)
        for path in self._deferred:
            if path.exists():
                path.unlink()


@pytest.fixture
def contract_harness() -> ContractHarness:
    harness = ContractHarness()
    try:
        yield harness
    finally:
        harness.close()


@pytest.fixture
def contract_module(contract_harness: ContractHarness) -> Any:
    contract = contract_harness.deploy()
    return sys.modules[type(contract._instance).__module__]


@pytest.fixture
def product_json() -> str:
    return (
        '{"brand":"Kubota","extra_id":"","manufacture_date":"",'
        '"model":"RTV520","serial_or_lot":"12000"}'
    )


@pytest.fixture
def kubota_url() -> str:
    return (
        "https://www.cpsc.gov/Recalls/2025/"
        "Kubota-Tractor-Corporation-Recalls-RTV-Series-Utility-Vehicles-"
        "Due-to-Crash-Hazard"
    )
