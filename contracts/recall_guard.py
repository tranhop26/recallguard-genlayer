# { "Depends": "py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6" }

import hashlib
import json
import re
import unicodedata
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Sequence
from urllib.parse import urlsplit

from genlayer import *


PRODUCT_FIELDS = {"brand", "model", "serial_or_lot", "manufacture_date", "extra_id"}
TEXT_MAX_CHARS = 160
URL_MAX_CHARS = 600
MAX_ATTEMPTS = 3
EVALUATION_WINDOW_SECONDS = 7 * 24 * 60 * 60
MAX_PAGE_CHARS = 12000
PAGINATION_MAX_LIMIT = 50
_SAFE_PATH = re.compile(r"/[A-Za-z0-9._~!$&'()*+,;=:@%/-]+")
_SHA256_HEX = re.compile(r"[0-9a-f]{64}")
_RECALL_NUMBER = re.compile(r"[0-9]{2}-[0-9]{3,4}")
FACT_IDS = ("brand", "model", "serial_or_lot", "manufacture_date", "extra_id")
FACT_STATUSES = ("MATCH", "OUTSIDE", "UNKNOWN", "NOT_APPLICABLE")
RISK_FLAGS = (
    "CONTRADICTORY_EVIDENCE",
    "UNAVAILABLE_SOURCE",
    "MALFORMED_SOURCE",
    "SUBJECT_MISMATCH",
    "NOTICE_MISMATCH",
    "INSUFFICIENT_IDENTITY",
    "EVALUATION_ERROR",
)
RESULT_FIELDS = {
    "schema_version",
    "authority",
    "source_url",
    "expected_recall_number",
    "observed_recall_number",
    "subject_hash",
    "input_hash",
    "content_hash",
    "retrieved_at",
    "facts",
    "verdict",
    "confidence",
    "risk_flags",
    "summary",
}
FACT_FIELDS = {"id", "status", "basis"}


@dataclass(frozen=True)
class ScopeFact:
    id: str
    status: str
    basis: str


@dataclass(frozen=True)
class EvaluationResult:
    schema_version: str
    authority: str
    source_url: str
    expected_recall_number: str
    observed_recall_number: str
    subject_hash: str
    input_hash: str
    content_hash: str
    retrieved_at: str
    facts: tuple[ScopeFact, ...]
    verdict: str
    confidence: int
    risk_flags: tuple[str, ...]
    summary: str


def _input_error(message: str) -> None:
    raise gl.vm.UserError(message)


def _reject_duplicate_json_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def _canonical_json(value) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), sort_keys=True)


def _normalize_text(value: str) -> str:
    if not isinstance(value, str):
        _input_error("text must be a string")
    if any((ord(char) < 32 and char not in "\t\n\r") or ord(char) == 127 for char in value):
        _input_error("text contains a control character")
    normalized = " ".join(unicodedata.normalize("NFC", value).split())
    if len(normalized) > TEXT_MAX_CHARS:
        _input_error("text exceeds release bounds")
    return normalized


def _canonical_public_cpsc_url(value: str) -> str:
    if not isinstance(value, str) or not 1 <= len(value) <= URL_MAX_CHARS:
        _input_error("recall URL length is outside release bounds")
    if "\\" in value:
        _input_error("recall URL path is ambiguous")
    try:
        parsed = urlsplit(value)
        port = parsed.port
    except ValueError:
        _input_error("recall URL is malformed")
    if parsed.scheme != "https" or parsed.hostname != "www.cpsc.gov":
        _input_error("recall URL must use the official CPSC HTTPS host")
    if parsed.username is not None or parsed.password is not None:
        _input_error("recall URL credentials are forbidden")
    if port not in (None, 443) or parsed.query or parsed.fragment:
        _input_error("recall URL contains forbidden components")
    path = parsed.path
    if not path.startswith("/Recalls/") or not _SAFE_PATH.fullmatch(path):
        _input_error("recall URL must identify a CPSC recall notice")
    lower_path = path.lower()
    if "/../" in path or "%2e" in lower_path or "%2f" in lower_path or "%5c" in lower_path:
        _input_error("recall URL path is ambiguous")
    canonical = "https://www.cpsc.gov" + path
    if canonical != value:
        _input_error("recall URL must already be canonical")
    return canonical


def _parse_product(raw_json: str) -> str:
    if not isinstance(raw_json, str) or len(raw_json) > 1200:
        _input_error("product JSON length is outside release bounds")
    try:
        value = json.loads(raw_json, object_pairs_hook=_reject_duplicate_json_keys)
    except (TypeError, ValueError):
        _input_error("product must be valid JSON with unique keys")
    if not isinstance(value, dict) or set(value) != PRODUCT_FIELDS:
        _input_error("product must contain exactly the release schema fields")
    normalized = {key: _normalize_text(value[key]) for key in sorted(PRODUCT_FIELDS)}
    if not normalized["brand"] or not normalized["model"]:
        _input_error("product brand and model are required")
    return _canonical_json(normalized)


def _normalize_iso8601(value: str) -> str:
    if not isinstance(value, str) or "T" not in value:
        _input_error("retrieval timestamp must be ISO-8601")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        _input_error("retrieval timestamp must be ISO-8601")
    if parsed.tzinfo is None:
        _input_error("retrieval timestamp must include timezone")
    return parsed.astimezone(timezone.utc).isoformat(timespec="seconds").replace(
        "+00:00", "Z"
    )


def _derive_verdict(statuses: Sequence[str], risk_flags: Sequence[str]) -> str:
    if isinstance(statuses, (str, bytes)) or isinstance(risk_flags, (str, bytes)):
        _input_error("semantic facts and risk flags must be sequences")
    try:
        facts = tuple(statuses)
        risks = tuple(risk_flags)
    except TypeError:
        _input_error("semantic facts and risk flags must be sequences")
    if not facts or any(value not in FACT_STATUSES for value in facts):
        _input_error("semantic fact status is invalid")
    if any(value not in RISK_FLAGS for value in risks) or len(set(risks)) != len(risks):
        _input_error("risk flags are invalid")
    if risks or "UNKNOWN" in facts:
        return "UNRESOLVED"
    if "OUTSIDE" in facts:
        if len(facts) >= 3 and facts[0] == "MATCH" and facts[1] == "MATCH":
            return "NOT_AFFECTED"
        return "UNRESOLVED"
    if all(value in ("MATCH", "NOT_APPLICABLE") for value in facts):
        return "AFFECTED"
    return "UNRESOLVED"


def _parse_evaluation_result(raw_json: str) -> EvaluationResult:
    if not isinstance(raw_json, str) or len(raw_json) > 8000:
        _input_error("evaluation result length is outside release bounds")
    try:
        raw = json.loads(raw_json, object_pairs_hook=_reject_duplicate_json_keys)
    except (TypeError, ValueError):
        _input_error("evaluation result must be valid JSON with unique keys")
    if not isinstance(raw, dict) or set(raw) != RESULT_FIELDS:
        _input_error("evaluation result must contain exactly the release schema fields")
    if raw["schema_version"] != "recallguard-evaluation-v1":
        _input_error("evaluation schema version is unsupported")
    if raw["authority"] != "CPSC_US_V1":
        _input_error("evaluation authority is unsupported")
    source_url = _canonical_public_cpsc_url(raw["source_url"])
    expected_number = raw["expected_recall_number"]
    observed_number = raw["observed_recall_number"]
    if not isinstance(expected_number, str) or not _RECALL_NUMBER.fullmatch(expected_number):
        _input_error("expected recall number is invalid")
    if not isinstance(observed_number, str) or not _RECALL_NUMBER.fullmatch(observed_number):
        _input_error("observed recall number is invalid")
    hashes = (raw["subject_hash"], raw["input_hash"], raw["content_hash"])
    if any(not isinstance(value, str) or not _SHA256_HEX.fullmatch(value) for value in hashes):
        _input_error("evaluation hash binding is invalid")
    retrieved_at = _normalize_iso8601(raw["retrieved_at"])
    raw_facts = raw["facts"]
    if not isinstance(raw_facts, list) or len(raw_facts) != len(FACT_IDS):
        _input_error("evaluation must contain all ordered semantic facts")
    facts = []
    for expected_id, raw_fact in zip(FACT_IDS, raw_facts):
        if not isinstance(raw_fact, dict) or set(raw_fact) != FACT_FIELDS:
            _input_error("semantic fact must contain exactly the release fields")
        fact_id = raw_fact["id"]
        status = raw_fact["status"]
        basis = _normalize_text(raw_fact["basis"])
        if fact_id != expected_id or status not in FACT_STATUSES or not 1 <= len(basis) <= 80:
            _input_error("semantic fact binding is invalid")
        facts.append(ScopeFact(fact_id, status, basis))
    confidence = raw["confidence"]
    if type(confidence) is not int or not 0 <= confidence <= 100:
        _input_error("confidence must be an integer from 0 through 100")
    raw_risks = raw["risk_flags"]
    if not isinstance(raw_risks, list):
        _input_error("risk flags must be a list")
    risk_flags = tuple(raw_risks)
    derived = _derive_verdict(tuple(fact.status for fact in facts), risk_flags)
    if raw["verdict"] != derived:
        _input_error("supplied verdict is inconsistent with semantic facts")
    summary = _normalize_text(raw["summary"])
    if not 1 <= len(summary) <= 1000:
        _input_error("evaluation summary length is outside release bounds")
    return EvaluationResult(
        "recallguard-evaluation-v1",
        "CPSC_US_V1",
        source_url,
        expected_number,
        observed_number,
        hashes[0],
        hashes[1],
        hashes[2],
        retrieved_at,
        tuple(facts),
        derived,
        confidence,
        tuple(sorted(risk_flags)),
        summary,
    )


def _decision_projection(result: EvaluationResult) -> str:
    return _canonical_json(
        {
            "authority": result.authority,
            "content_hash": result.content_hash,
            "expected_recall_number": result.expected_recall_number,
            "facts": [
                {"basis": fact.basis, "id": fact.id, "status": fact.status}
                for fact in result.facts
            ],
            "input_hash": result.input_hash,
            "observed_recall_number": result.observed_recall_number,
            "retrieved_at": result.retrieved_at,
            "risk_flags": list(result.risk_flags),
            "schema_version": result.schema_version,
            "source_url": result.source_url,
            "subject_hash": result.subject_hash,
            "verdict": result.verdict,
        }
    )


def _semantic_equivalence(leader_result: str, validator_result: str) -> bool:
    try:
        leader = _parse_evaluation_result(leader_result)
        validator = _parse_evaluation_result(validator_result)
    except Exception:
        return False
    return _decision_projection(leader) == _decision_projection(validator)


def _message_time_seconds() -> int:
    raw = gl.message_raw.get("datetime")
    normalized = _normalize_iso8601(raw)
    return int(datetime.fromisoformat(normalized.replace("Z", "+00:00")).timestamp())


class RecallGuard(gl.Contract):
    cases: TreeMap[str, str]
    case_ids: DynArray[str]
    creator_nonces: TreeMap[str, u256]
    attempts: TreeMap[str, str]
    attempt_ids_by_case: TreeMap[str, str]
    attempt_fingerprints: TreeMap[str, bool]

    def __init__(self):
        pass

    @gl.public.write
    def register_case(
        self, recall_url: str, expected_recall_number: str, product_json: str
    ) -> str:
        source_url = _canonical_public_cpsc_url(recall_url)
        if not isinstance(expected_recall_number, str) or not _RECALL_NUMBER.fullmatch(
            expected_recall_number
        ):
            _input_error("expected recall number is invalid")
        canonical_product = _parse_product(product_json)
        subject_hash = hashlib.sha256(canonical_product.encode("utf-8")).hexdigest()
        creator = str(gl.message.sender_address).lower()
        creator_nonce = int(self.creator_nonces.get(creator, u256(0)))
        created_at = _message_time_seconds()
        id_payload = _canonical_json(
            {
                "chain_id": int(gl.message.chain_id),
                "contract_address": str(gl.message.contract_address).lower(),
                "creator": creator,
                "creator_nonce": creator_nonce,
                "domain": "recallguard:case:v1",
                "expected_recall_number": expected_recall_number,
                "policy_version": "recallguard-cpsc-v1",
                "source_url": source_url,
                "subject_hash": subject_hash,
            }
        )
        case_id = hashlib.sha256(id_payload.encode("utf-8")).hexdigest()
        if case_id in self.cases:
            _input_error("case ID already exists")
        record = _canonical_json(
            {
                "attempt_count": 0,
                "case_id": case_id,
                "created_at": created_at,
                "creator": creator,
                "creator_nonce": creator_nonce,
                "evaluation_deadline": created_at + EVALUATION_WINDOW_SECONDS,
                "expected_recall_number": expected_recall_number,
                "latest_attempt_id": "",
                "policy_version": "recallguard-cpsc-v1",
                "product_json": canonical_product,
                "source_url": source_url,
                "state": "OPEN",
                "subject_hash": subject_hash,
            }
        )
        self.cases[case_id] = record
        self.case_ids.append(case_id)
        self.creator_nonces[creator] = u256(creator_nonce + 1)
        return case_id

    @gl.public.view
    def get_config(self) -> str:
        return _canonical_json(
            {
                "authority": "CPSC_US_V1",
                "contract_classification": "INTENTIONALLY_FROZEN",
                "evaluation_window_seconds": EVALUATION_WINDOW_SECONDS,
                "max_attempts": MAX_ATTEMPTS,
                "max_page_chars": MAX_PAGE_CHARS,
                "policy_version": "recallguard-cpsc-v1",
                "schema_version": "recallguard-evaluation-v1",
            }
        )

    @gl.public.view
    def get_case(self, case_id: str) -> str:
        if not isinstance(case_id, str) or case_id not in self.cases:
            _input_error("case does not exist")
        return self.cases[case_id]

    @gl.public.view
    def get_latest_attempt_id(self, case_id: str) -> str:
        if not isinstance(case_id, str) or case_id not in self.cases:
            _input_error("case does not exist")
        return json.loads(self.cases[case_id])["latest_attempt_id"]

    @gl.public.view
    def list_case_ids(self, offset: int, limit: int) -> str:
        if (
            type(offset) is not int
            or offset < 0
            or offset > len(self.case_ids)
            or type(limit) is not int
            or not 1 <= limit <= PAGINATION_MAX_LIMIT
        ):
            _input_error("pagination range is invalid")
        end = min(offset + limit, len(self.case_ids))
        page = []
        for index in range(offset, end):
            page.append(self.case_ids[index])
        return _canonical_json(page)
