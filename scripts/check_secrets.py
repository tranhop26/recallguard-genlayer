from __future__ import annotations

from pathlib import Path
import re
import subprocess
import sys


PRIVATE_KEY = re.compile(r"(?<![0-9A-Fa-f])(?:0x)?[0-9A-Fa-f]{64}(?![0-9A-Fa-f])")
PUBLIC_TX_URL = re.compile(r"/tx/0x[0-9A-Fa-f]{64}")
PUBLIC_JSON_HASH = re.compile(
    r'"(?:deploymentTransactionHash|sourceSha256|input_hash|content_hash|subject_hash|attempt_id|latest_attempt_id|case_id)"\s*:\s*"(?:0x)?[0-9A-Fa-f]{64}"'
)
PUBLIC_JSON_TX_HASH = re.compile(
    r'"(?:deployment|registration|evaluation|replayRejected)"\s*:\s*"0x[0-9A-Fa-f]{64}"'
)
ZERO_ADDRESS = "0x" + "0" * 40
TEXT_SUFFIXES = {
    "",
    ".env",
    ".example",
    ".json",
    ".md",
    ".py",
    ".toml",
    ".ts",
    ".txt",
    ".yaml",
    ".yml",
}
GENERATED_DIRECTORIES = {"node_modules", "work", "outputs", "artifacts", "__pycache__"}


def _tracked_paths(root: Path) -> list[Path] | None:
    if not (root / ".git").exists():
        return None
    completed = subprocess.run(
        ["git", "ls-files", "-z"],
        cwd=root,
        capture_output=True,
        check=True,
    )
    return [root / item.decode("utf-8") for item in completed.stdout.split(b"\0") if item]


def _all_paths(root: Path) -> list[Path]:
    return [path for path in root.rglob("*") if path.is_file()]


def scan_repository(root: Path) -> list[str]:
    root = root.resolve()
    tracked = _tracked_paths(root)
    paths = tracked if tracked is not None else _all_paths(root)
    findings: list[str] = []

    if tracked is None:
        for directory in sorted(GENERATED_DIRECTORIES):
            if (root / directory).exists():
                findings.append(f"{directory}: generated directory")

    for path in paths:
        relative = path.relative_to(root).as_posix()
        lowered_parts = {part.lower() for part in path.relative_to(root).parts}
        if lowered_parts & GENERATED_DIRECTORIES:
            findings.append(f"{relative}: generated directory")
            continue
        if path.name == ".env":
            findings.append(f"{relative}: tracked environment file")
        if path.name.lower() in {"agents.md", "conversation.md", "chat.md", "task.md"}:
            findings.append(f"{relative}: agent instruction artifact")
        if path.suffix.lower() not in TEXT_SUFFIXES and path.name != ".env":
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        secret_candidate_text = PUBLIC_TX_URL.sub("/tx/[public-hash]", text)
        secret_candidate_text = PUBLIC_JSON_HASH.sub('"publicHash":"[public-hash]"', secret_candidate_text)
        secret_candidate_text = PUBLIC_JSON_TX_HASH.sub('"publicTx":"[public-hash]"', secret_candidate_text)
        if PRIVATE_KEY.search(secret_candidate_text):
            findings.append(f"{relative}: private key material")
        if "manifest" in path.name.lower() and ZERO_ADDRESS.lower() in text.lower():
            findings.append(f"{relative}: placeholder deployment")
    return sorted(set(findings))


def main() -> int:
    findings = scan_repository(Path.cwd())
    for finding in findings:
        print(finding)
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
