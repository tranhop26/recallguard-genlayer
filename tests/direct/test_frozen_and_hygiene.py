from pathlib import Path
import json

import pytest

from scripts.check_secrets import scan_repository


def test_runtime_config_has_no_privileged_authority(contract_harness):
    contract = contract_harness.deploy()
    config = json.loads(contract.get_config())
    assert config["contract_classification"] == "INTENTIONALLY_FROZEN"
    assert set(config) == {
        "authority",
        "contract_classification",
        "evaluation_window_seconds",
        "max_attempts",
        "max_page_chars",
        "policy_version",
        "schema_version",
    }


def test_contract_state_survives_strict_pickling(
    contract_harness, kubota_url, product_json
):
    contract_harness.vm.check_pickling = True
    contract = contract_harness.deploy()
    case_id = contract.register_case(kubota_url, "25-249", product_json)
    assert json.loads(contract.get_case(case_id))["state"] == "OPEN"


def test_secret_scan_accepts_clean_release_tree(tmp_path: Path):
    (tmp_path / "contracts").mkdir()
    (tmp_path / "contracts" / "safe.py").write_text("POLICY = 'recallguard-cpsc-v1'\n")
    (tmp_path / ".env.example").write_text("GENLAYER_RPC_URL=https://example.test\n")
    assert scan_repository(tmp_path) == []


def test_secret_scan_accepts_explicit_public_evidence_fields(tmp_path: Path):
    public_hash = "a" * 64
    (tmp_path / "evidence.md").write_text(
        f"https://explorer-studio.genlayer.com/tx/0x{public_hash}\n"
    )
    (tmp_path / "deployment.json").write_text(
        json.dumps(
            {
                "deploymentTransactionHash": "0x" + public_hash,
                "sourceSha256": public_hash,
                "latest_attempt_id": public_hash,
                "transactions": {
                    "deployment": "0x" + public_hash,
                    "registration": "0x" + public_hash,
                    "evaluation": "0x" + public_hash,
                    "replayRejected": "0x" + public_hash,
                },
            }
        )
    )
    assert scan_repository(tmp_path) == []


@pytest.mark.parametrize(
    ("relative", "contents", "category"),
    [
        (".env", "GENLAYER_PRIVATE_KEY=" + "1" * 64, "tracked environment file"),
        ("key.txt", "0x" + "1" * 64, "private key material"),
        ("manifest.json", '{"contractAddress":"0x' + "0" * 40 + '"}', "placeholder deployment"),
        ("conversation.md", "# AGENTS.md instructions", "agent instruction artifact"),
    ],
)
def test_secret_scan_rejects_unsafe_public_artifact(
    tmp_path: Path, relative: str, contents: str, category: str
):
    path = tmp_path / relative
    path.write_text(contents)
    findings = scan_repository(tmp_path)
    assert any(category in finding for finding in findings)
    assert all("1" * 64 not in finding for finding in findings)


@pytest.mark.parametrize("directory", ["node_modules", "work", "outputs", "artifacts"])
def test_secret_scan_rejects_generated_directory(tmp_path: Path, directory: str):
    path = tmp_path / directory
    path.mkdir()
    (path / "file.txt").write_text("generated")
    assert any("generated directory" in finding for finding in scan_repository(tmp_path))
