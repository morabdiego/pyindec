"""Cliente minimalista para el Catálogo API-INDEC."""

from __future__ import annotations

from collections.abc import Iterable
import os
from pathlib import Path
import re
from typing import Any

import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from .catalog import EndpointInfo, list_endpoints, resolve_endpoint
from .exceptions import IndecAPIError, IndecAuthError

DEFAULT_BASE_URL = "https://api.indec.gob.ar/v1"
MAX_PAGE_SIZE = 1000
_TOKEN_ENV_VARS = ("INDEC_API_TOKEN", "API_KEY")
_POSTGREST_OPS = frozenset({"eq", "neq", "gt", "gte", "lt", "lte", "like", "ilike", "in", "is"})
_RANGE_RE = re.compile(r"^(?:(?:items|rows)\s+)?(?:(\d+)-(\d+)|\*)/(\d+|\*)$")


def _load_dotenv_token(path: Path | None = None) -> str | None:
    p = path or (Path.cwd() / ".env")
    if not p.is_file():
        return None
    try:
        for line in p.read_text(encoding="utf-8").splitlines():
            s = line.strip().removeprefix("export ").strip()
            if s and not s.startswith("#") and "=" in s:
                k, v = s.split("=", 1)
                if k.strip() in _TOKEN_ENV_VARS and (val := v.strip().strip("'\"")):
                    return val
    except OSError:
        pass
    return None


def _to_str(val: Any) -> str:
    if isinstance(val, bool):
        return "true" if val else "false"
    return str(val)


def _encode_filter(val: Any) -> str:
    """Convierte un valor Python en expresión de filtro PostgREST."""
    if isinstance(val, (list, tuple, set, frozenset)):
        items = [_to_str(x) for x in val]
        if not items:
            raise ValueError("Un filtro de lista no puede estar vacío.")
        return f"in.({','.join(items)})"
    if isinstance(val, str) and "." in val and val.split(".", 1)[0] in _POSTGREST_OPS:
        return val
    return f"eq.{_to_str(val)}"


def _parse_total_count(content_range: str | None) -> int | None:
    if not content_range or not (m := _RANGE_RE.match(content_range.strip())):
        return None
    total = m.group(3)
    return int(total) if total and total != "*" else None


def _build_params(
    endpoint_info: EndpointInfo | None,
    filters: dict[str, Any],
    *,
    limit: int,
    offset: int,
    paginate: bool,
) -> list[tuple[str, str]]:
    col_map = {c.lower(): c for c in endpoint_info.columns} if endpoint_info else {}
    params: list[tuple[str, str]] = [("limit", str(limit)), ("offset", str(offset))]
    if paginate and endpoint_info and endpoint_info.pagination_key:
        params.append(("order", ",".join(endpoint_info.pagination_key)))
    for col, val in filters.items():
        if val is not None:
            norm_col = col_map.get(col.strip().lower(), col.strip())
            params.append((norm_col, _encode_filter(val)))
    return params


class IndecClient:
    """Cliente simple para la API del INDEC que devuelve DataFrames de pandas.

    Encapsula autenticación JWT, reintentos HTTP, normalización de mayúsculas en
    columnas y paginación determinística de PostgREST.
    """

    def __init__(
        self,
        token: str | None = None,
        *,
        base_url: str | None = None,
        timeout: float = 30.0,
        max_retries: int = 3,
        session: requests.Session | None = None,
        load_dotenv: bool = True,
    ) -> None:
        raw = token or next((os.environ[k] for k in _TOKEN_ENV_VARS if os.environ.get(k)), None)
        if not raw and load_dotenv:
            raw = _load_dotenv_token()
        if raw and raw.lower().startswith("bearer "):
            raw = raw[7:].strip()

        self.token: str | None = raw
        self.base_url: str = (base_url or os.environ.get("INDEC_API_URL") or DEFAULT_BASE_URL).rstrip("/")
        self.timeout: float = timeout
        self._owns_session = session is None
        self._session = session or requests.Session()
        self.get = _EndpointGetter(self)

        if self._owns_session and max_retries > 0:
            retry = Retry(
                total=max_retries,
                backoff_factor=0.5,
                status_forcelist=(429, 500, 502, 503, 504),
                allowed_methods=frozenset({"GET"}),
                raise_on_status=False,
            )
            adapter = HTTPAdapter(max_retries=retry)
            self._session.mount("https://", adapter)
            self._session.mount("http://", adapter)

    def close(self) -> None:
        if self._owns_session:
            self._session.close()

    def __enter__(self) -> IndecClient:
        return self

    def __exit__(self, *_: Any) -> None:
        self.close()

    def endpoints(self) -> pd.DataFrame:
        """Lista los 19 endpoints oficiales disponibles."""
        return list_endpoints()

    def _fetch(
        self,
        endpoint: str,
        *,
        limit: int | None = None,
        offset: int = 0,
        **filters: Any,
    ) -> pd.DataFrame:
        if offset < 0:
            raise ValueError(f"'offset' no puede ser negativo ({offset}).")
        if limit is not None and not (1 <= limit <= MAX_PAGE_SIZE):
            raise ValueError(f"'limit' debe estar entre 1 y {MAX_PAGE_SIZE} ({limit}).")

        info = resolve_endpoint(endpoint)
        path = info.path if info else f"/{endpoint.strip().lstrip('/')}"

        if limit is not None:
            params = _build_params(info, filters, limit=limit, offset=offset, paginate=False)
            rows, _ = self._request_page(path, params=params, exact_count=False)
            return pd.DataFrame(rows)

        all_rows: list[dict[str, Any]] = []
        current_offset = offset
        total: int | None = None
        first = True
        while True:
            params = _build_params(info, filters, limit=MAX_PAGE_SIZE, offset=current_offset, paginate=True)
            rows, page_total = self._request_page(path, params=params, exact_count=first)
            first = False
            if page_total is not None:
                total = page_total
            all_rows.extend(rows)
            if len(rows) < MAX_PAGE_SIZE or (total is not None and current_offset + len(rows) >= total):
                break
            current_offset += len(rows)
        return pd.DataFrame(all_rows)

    def _request_page(
        self,
        path: str,
        *,
        params: Iterable[tuple[str, str]],
        exact_count: bool,
    ) -> tuple[list[dict[str, Any]], int | None]:
        if not self.token:
            raise IndecAuthError(
                "No se configuró un token JWT. Páselo como IndecClient(token='...') o defina INDEC_API_TOKEN."
            )
        headers = {
            "Authorization": f"Bearer {self.token}",
            "Accept": "application/json",
            "User-Agent": "pyindec/0.2.0",
        }
        if exact_count:
            headers["Prefer"] = "count=exact"

        resp = self._session.get(
            f"{self.base_url}{path}",
            params=list(params),
            headers=headers,
            timeout=self.timeout,
        )
        if not (200 <= resp.status_code < 300):
            self._raise_error(resp)

        data = resp.json() if resp.content else []
        rows = data if isinstance(data, list) else [data]
        cr = resp.headers.get("Content-Range") or resp.headers.get("content-range")
        return rows, _parse_total_count(cr)

    @staticmethod
    def _raise_error(resp: requests.Response) -> None:
        msg = f"Error HTTP {resp.status_code} al consultar {resp.url}"
        code = details = hint = None
        try:
            payload = resp.json()
            if isinstance(payload, dict):
                code = payload.get("code")
                msg = payload.get("message") or payload.get("error") or msg
                details, hint = payload.get("details"), payload.get("hint")
        except ValueError:
            if text := (resp.text or "").strip():
                msg = text[:500]
        if resp.status_code == 401:
            raise IndecAuthError(msg)
        raise IndecAPIError(msg, status_code=resp.status_code, code=code, details=details, hint=hint)


class _EndpointGetter:
    """Interfaz invocable ``client.get(...)`` con atajos cortos ``client.get.<endpoint>(...)``."""

    __slots__ = ("_client",)

    def __init__(self, client: IndecClient) -> None:
        self._client = client

    def __call__(
        self,
        endpoint: str,
        *,
        limit: int | None = None,
        offset: int = 0,
        **filters: Any,
    ) -> pd.DataFrame:
        """Consulta un endpoint del INDEC por nombre/alias y devuelve un ``DataFrame``.

        Si ``limit`` es ``None`` (por defecto), pagina automáticamente todas las
        filas que coincidan. Si se indica ``limit`` (1..1000), trae una página.
        """
        return self._client._fetch(endpoint, limit=limit, offset=offset, **filters)

    def ipi_manufacturero(self, *, limit: int | None = None, offset: int = 0, **filters: Any) -> pd.DataFrame:
        return self("ipi_manufacturero", limit=limit, offset=offset, **filters)

    def ipi_minero(self, *, limit: int | None = None, offset: int = 0, **filters: Any) -> pd.DataFrame:
        return self("ipi_minero", limit=limit, offset=offset, **filters)

    def poblacion_departamento(self, *, limit: int | None = None, offset: int = 0, **filters: Any) -> pd.DataFrame:
        return self("estimaciones_poblacion_departamento_2022_2035", limit=limit, offset=offset, **filters)

    def poblacion_jurisdiccion(self, *, limit: int | None = None, offset: int = 0, **filters: Any) -> pd.DataFrame:
        return self("proyecciones_poblacion_jurisdiccion_2022_2040", limit=limit, offset=offset, **filters)

    def poblacion_nacional(self, *, limit: int | None = None, offset: int = 0, **filters: Any) -> pd.DataFrame:
        return self("proyecciones_poblacion_nacional_2022_2040", limit=limit, offset=offset, **filters)

    def ipc(self, *, limit: int | None = None, offset: int = 0, **filters: Any) -> pd.DataFrame:
        return self("ipc_nacional", limit=limit, offset=offset, **filters)

    def canastas_cba_cbt(self, *, limit: int | None = None, offset: int = 0, **filters: Any) -> pd.DataFrame:
        return self("valorizacion_canastas_cba_cbt", limit=limit, offset=offset, **filters)

    def salarios(self, *, limit: int | None = None, offset: int = 0, **filters: Any) -> pd.DataFrame:
        return self("indice_salarios", limit=limit, offset=offset, **filters)

    def icc(self, *, limit: int | None = None, offset: int = 0, **filters: Any) -> pd.DataFrame:
        return self("icc_precios_construccion", limit=limit, offset=offset, **filters)

    def obras_publicas(self, *, limit: int | None = None, offset: int = 0, **filters: Any) -> pd.DataFrame:
        return self("redeterminacion_precios_contratos_obras_publicas", limit=limit, offset=offset, **filters)

    def sipm(self, *, limit: int | None = None, offset: int = 0, **filters: Any) -> pd.DataFrame:
        return self("sipm_precios_mayoristas", limit=limit, offset=offset, **filters)

    def emae(self, *, limit: int | None = None, offset: int = 0, **filters: Any) -> pd.DataFrame:
        return self("estimador-mensual-de-actividad-economica-nivel-general", limit=limit, offset=offset, **filters)

    def emae_sectores(self, *, limit: int | None = None, offset: int = 0, **filters: Any) -> pd.DataFrame:
        return self("estimador-mensual-de-actividad-economica-sectores", limit=limit, offset=offset, **filters)

    def pobreza(self, *, limit: int | None = None, offset: int = 0, **filters: Any) -> pd.DataFrame:
        return self("pobreza_eph", limit=limit, offset=offset, **filters)

    def mercado_trabajo(self, *, limit: int | None = None, offset: int = 0, **filters: Any) -> pd.DataFrame:
        return self("mercado_trabajo_eph", limit=limit, offset=offset, **filters)

    def canasta_crianza(self, *, limit: int | None = None, offset: int = 0, **filters: Any) -> pd.DataFrame:
        return self("canasta-crianza", limit=limit, offset=offset, **filters)

    def comex_nomenclaturas(self, *, limit: int | None = None, offset: int = 0, **filters: Any) -> pd.DataFrame:
        return self("comercio_exterior_nomenclaturas", limit=limit, offset=offset, **filters)

    def exportaciones(self, *, limit: int | None = None, offset: int = 0, **filters: Any) -> pd.DataFrame:
        return self("comercio_exterior_exportacion_bienes", limit=limit, offset=offset, **filters)

    def importaciones(self, *, limit: int | None = None, offset: int = 0, **filters: Any) -> pd.DataFrame:
        return self("comercio_exterior_importacion_bienes", limit=limit, offset=offset, **filters)
