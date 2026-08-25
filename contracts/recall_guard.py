# { "Depends": "py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6" }

import json
import re
import unicodedata
from urllib.parse import urlsplit

from genlayer import *


PRODUCT_FIELDS = {"brand", "model", "serial_or_lot", "manufacture_date", "extra_id"}
TEXT_MAX_CHARS = 160
URL_MAX_CHARS = 600
_SAFE_PATH = re.compile(r"/[A-Za-z0-9._~!$&'()*+,;=:@%/-]+")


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


class RecallGuard(gl.Contract):
    def __init__(self):
        pass

