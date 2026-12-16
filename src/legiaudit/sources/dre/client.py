"""Polite client for DRE consolidated-legislation JSON.

The public site is an OutSystems application. Consolidated text and the
amendment timeline come from its screen-service POSTs. There is no documented
API. API versions are read from the current screen scripts so a redeploy fails
loudly instead of being hardcoded forever.
"""

from __future__ import annotations

import copy
import json
import re
import threading
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from importlib import resources
from typing import Any
from urllib.parse import urlparse

import httpx
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from legiaudit import PARSER_VERSION
from legiaudit.sources.guard import assert_may_store

USER_AGENT = (
    "auditoria-legislativa/0.2 (+https://github.com/yousefebrahimi0/auditoria-legislativa)"
)
ORIGIN = "https://diariodarepublica.pt"
MODULE_VERSION_URL = ORIGIN + "/dr/moduleservices/moduleversioninfo"
MODULE_INFO_URL = ORIGIN + "/dr/moduleservices/moduleinfo"
MIN_INTERVAL_SECONDS = 1.0

DATA_ACTIONS = (
    "DataActionGetDiplomaFragByIdAndApplicationSetting",
    "DataActionGetData",
    "DataActionGetConsolidacaoByDiplomaFrag",
)
CALL_DATA = re.compile(
    r'callDataAction\("([^"]+)",\s*"[^"]+",\s*"(screenservices/[^"]+)",\s*"([^"]+)"'
)
CSRF_RE = re.compile(r'AnonymousCSRFToken="([^"]+)"')
FALLBACK_CSRF = "T6C+9iB49TLra4jEsMeSckDMNhQ="


class DreError(RuntimeError):
    def __init__(self, message: str, *, status: int | None = None) -> None:
        super().__init__(message)
        self.status = status


class DreRetry(DreError):
    pass


@dataclass(frozen=True)
class ScreenAction:
    name: str
    path: str
    api_version: str


class _HostPacer:
    def __init__(self, interval: float) -> None:
        self.interval = interval
        self._lock = threading.Lock()
        self._next: dict[str, float] = {}

    def wait(self, url: str) -> None:
        host = urlparse(url).netloc
        with self._lock:
            now = time.monotonic()
            earliest = self._next.get(host, now)
            delay = max(0.0, earliest - now)
            self._next[host] = max(now, earliest) + self.interval
        if delay:
            time.sleep(delay)


class DreClient:
    def __init__(self, *, interval: float = MIN_INTERVAL_SECONDS) -> None:
        self._pacer = _HostPacer(interval)
        self._http = httpx.Client(
            headers={"User-Agent": USER_AGENT},
            timeout=httpx.Timeout(120.0, connect=30.0),
            follow_redirects=True,
        )
        self.version_token: str | None = None
        self.csrf_token: str = FALLBACK_CSRF
        self.actions: dict[str, ScreenAction] = {}
        self.requests_made = 0
        self._screen = json.loads(
            resources.files("legiaudit.sources.dre")
            .joinpath("legcons_detalhe_screen.json")
            .read_text(encoding="utf-8")
        )
        self._timeline = json.loads(
            resources.files("legiaudit.sources.dre")
            .joinpath("timeline_screen.json")
            .read_text(encoding="utf-8")
        )

    def close(self) -> None:
        self._http.close()

    def __enter__(self) -> DreClient:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def prepare(self) -> None:
        """Load the version token, CSRF token and screen API versions."""
        version = self._get_json(MODULE_VERSION_URL)
        token = version.get("versionToken")
        if not isinstance(token, str) or not token:
            raise DreError("moduleversioninfo did not return a versionToken")
        self.version_token = token
        info = self._get_json(f"{MODULE_INFO_URL}?{token}")
        versions = info.get("manifest", {}).get("urlVersions", {})
        if not isinstance(versions, dict):
            raise DreError("moduleinfo has no urlVersions map")
        self._load_csrf(versions)
        self._load_actions(versions)
        missing = [name for name in DATA_ACTIONS if name not in self.actions]
        if missing:
            raise DreError("DRE scripts no longer expose " + ", ".join(missing))

    def fetch_bytes(self, url: str) -> tuple[int, bytes, str]:
        assert_may_store("dre", url)
        response = self._request("GET", url, headers={"Accept": "*/*"})
        return response.status_code, response.content, str(response.url)

    def fetch_consolidated(self, page_url: str) -> dict[str, Any]:
        """Return raw diploma, tree and timeline payloads for one consolidated URL."""
        if not self.version_token or not self.actions:
            self.prepare()
        tipo, key, year, frag_id = parse_consolidated_url(page_url)
        screen = self._screen_variables(tipo, key, year, frag_id)
        diploma_name = "DataActionGetDiplomaFragByIdAndApplicationSetting"
        diploma, diploma_raw, diploma_status = self._post_data_action(diploma_name, screen)
        _apply_diploma(screen, diploma)
        tree_name = "DataActionGetData"
        tree, tree_raw, tree_status = self._post_data_action(tree_name, screen)
        timeline_vars = copy.deepcopy(self._timeline["variables"])
        today = datetime.now(UTC).date().isoformat()
        timeline_vars["DiplomaLegisId"] = str(_diploma_legis_id(diploma))
        timeline_vars["DiplomaFragId"] = str(frag_id)
        timeline_vars["Data"] = today
        timeline_name = "DataActionGetConsolidacaoByDiplomaFrag"
        timeline, timeline_raw, timeline_status = self._post_data_action(timeline_name, timeline_vars)
        return {
            "page_url": page_url,
            "tipo": tipo,
            "key": key,
            "year": year,
            "frag_id": str(frag_id),
            "version_token": self.version_token,
            "fetched_at": datetime.now(UTC).isoformat(),
            "parser_version": PARSER_VERSION,
            "diploma": diploma,
            "tree": tree,
            "timeline": timeline,
            "raw": {
                "diploma": (diploma_raw, diploma_status),
                "tree": (tree_raw, tree_status),
                "timeline": (timeline_raw, timeline_status),
            },
            "endpoints": {
                "diploma": ORIGIN + "/dr/" + self.actions[diploma_name].path,
                "tree": ORIGIN + "/dr/" + self.actions[tree_name].path,
                "timeline": ORIGIN + "/dr/" + self.actions[timeline_name].path,
            },
        }

    def _screen_variables(self, tipo: str, key: str, year: int, frag_id: str) -> dict[str, Any]:
        variables = copy.deepcopy(self._screen["variables"])
        today = datetime.now(UTC).date().isoformat()
        variables["Tipo"] = tipo
        variables["Key"] = key
        variables["Ano"] = year
        variables["DiplomaFragId"] = frag_id
        variables["DataSelecionada"] = today
        variables["DataAux"] = today
        return variables

    def _post_data_action(
        self, name: str, variables: dict[str, Any]
    ) -> tuple[dict[str, Any], bytes, int]:
        action = self.actions[name]
        payload = {
            "versionInfo": {
                "moduleVersion": self.version_token,
                "apiVersion": action.api_version,
            },
            "viewName": self._screen["viewName"],
            "screenData": {"variables": variables},
            "clientVariables": copy.deepcopy(self._screen["clientVariables"]),
        }
        url = ORIGIN + "/dr/" + action.path
        body = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        response = self._request(
            "POST",
            url,
            content=body,
            headers={
                "Accept": "application/json",
                "Content-Type": "application/json; charset=UTF-8",
                "X-CSRFToken": self.csrf_token,
            },
        )
        try:
            parsed = response.json()
        except json.JSONDecodeError as exc:
            raise DreError(f"{name} returned non-JSON ({response.status_code})") from exc
        if parsed.get("exception"):
            message = parsed["exception"].get("message", "")
            raise DreError(f"{name} failed: {message}")
        version_info = parsed.get("versionInfo") or {}
        if version_info.get("hasApiVersionChanged") or version_info.get("hasModuleVersionChanged"):
            raise DreError(
                f"{name} reports a DRE redeploy (module or API version changed). "
                "Refresh scripts and retry the act."
            )
        data = parsed.get("data")
        if not isinstance(data, dict):
            raise DreError(f"{name} returned no data object")
        return data, response.content, response.status_code

    def _load_csrf(self, versions: dict[str, Any]) -> None:
        script = _versioned(versions, "/dr/scripts/OutSystems.js")
        if script is None:
            return
        _status, body, _final = self.fetch_bytes(ORIGIN + script)
        match = CSRF_RE.search(body.decode("utf-8", errors="replace"))
        if match:
            self.csrf_token = match.group(1)

    def _load_actions(self, versions: dict[str, Any]) -> None:
        scripts = [
            "/dr/scripts/dr.LegislacaoConsolidada.LegCons_Detalhe.mvc.js",
            "/dr/scripts/dr.LegislacaoConsolidada.AlteracoesTimelineByDiplomaLegisId.mvc.js",
        ]
        for path in scripts:
            versioned = _versioned(versions, path)
            if versioned is None:
                raise DreError(f"moduleinfo has no URL for {path}")
            _status, body, _final = self.fetch_bytes(ORIGIN + versioned)
            text = body.decode("utf-8", errors="replace")
            for name, service_path, api_version in CALL_DATA.findall(text):
                if name in DATA_ACTIONS:
                    self.actions[name] = ScreenAction(name, service_path, api_version)

    @retry(
        retry=retry_if_exception_type((httpx.TransportError, DreRetry)),
        wait=wait_exponential(multiplier=1, min=1, max=20),
        stop=stop_after_attempt(4),
        reraise=True,
    )
    def _request(self, method: str, url: str, **kwargs: Any) -> httpx.Response:
        assert_may_store("dre", url)
        self._pacer.wait(url)
        self.requests_made += 1
        response = self._http.request(method, url, **kwargs)
        if response.status_code == 429 or response.status_code >= 500:
            raise DreRetry(f"{method} {url} -> {response.status_code}", status=response.status_code)
        if response.status_code >= 400:
            raise DreError(f"{method} {url} -> {response.status_code}", status=response.status_code)
        return response

    def _get_json(self, url: str) -> dict[str, Any]:
        _status, body, _final = self.fetch_bytes(url)
        try:
            parsed = json.loads(body)
        except json.JSONDecodeError as exc:
            raise DreError(f"Expected JSON from {url}") from exc
        if not isinstance(parsed, dict):
            raise DreError(f"Expected a JSON object from {url}")
        return parsed


def parse_consolidated_url(url: str) -> tuple[str, str, int, str]:
    """Return (tipo, key, year, diplomaFragId) from a consolidated page URL."""
    path = urlparse(url).path.rstrip("/")
    marker = "/legislacao-consolidada/"
    if marker not in path:
        raise DreError(f"Not a consolidated-legislation URL: {url}")
    rest = path.split(marker, 1)[1]
    parts = rest.split("/")
    if len(parts) < 2:
        raise DreError(f"Consolidated URL is missing tipo/key: {url}")
    tipo, key = parts[0], parts[1]
    bits = key.split("-")
    if len(bits) < 2 or not bits[0].isdigit() or not bits[1].isdigit():
        raise DreError(f"Consolidated key is not year-id: {key}")
    return tipo, key, int(bits[0]), bits[1]


def _diploma_legis_id(diploma: dict[str, Any]) -> str:
    detail = diploma.get("ConsolidadaConteudoDetalhe") or {}
    legis = detail.get("DiplomaLegis") or {}
    value = legis.get("Id") or (detail.get("DiplomaFrag") or {}).get("DiplomaLegisId")
    if value in (None, "", 0, "0"):
        raise DreError("Diploma response did not include DiplomaLegis.Id")
    return str(value)


def _apply_diploma(variables: dict[str, Any], diploma: dict[str, Any]) -> None:
    slot = variables["GetDiplomaFragByIdAndApplicationSetting"]
    _merge(slot, diploma)
    slot["DataFetchStatus"] = 1
    detail = diploma.get("ConsolidadaConteudoDetalhe") or {}
    legis = detail.get("DiplomaLegis") or {}
    frag = detail.get("DiplomaFrag") or {}
    variables["DiplomaLegisId"] = str(_diploma_legis_id(diploma))
    if legis.get("ConteudoTitle"):
        variables["TituloAux"] = legis["ConteudoTitle"]
    if legis.get("Sumario"):
        variables["SumarioAux"] = legis["Sumario"]
    if frag.get("ConteudoTitle") and not variables.get("TituloAux"):
        variables["TituloAux"] = frag["ConteudoTitle"]


def _merge(dst: dict[str, Any], src: dict[str, Any]) -> None:
    for key, value in src.items():
        current = dst.get(key)
        if isinstance(current, dict) and isinstance(value, dict):
            _merge(current, value)
        else:
            dst[key] = value


def _versioned(versions: dict[str, Any], path: str) -> str | None:
    query = versions.get(path)
    if not isinstance(query, str):
        return None
    if not query.startswith("?"):
        query = "?" + query
    return path + query
