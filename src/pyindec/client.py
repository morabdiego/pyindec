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

from ._version import __version__
from .catalog import EndpointInfo, list_endpoints, resolve_endpoint
from .exceptions import IndecAPIError, IndecAuthError

DEFAULT_BASE_URL = "https://api.indec.gob.ar/v1"
MAX_PAGE_SIZE = 1000
_TOKEN_ENV_VARS = ("INDEC_API_TOKEN", "INDEC_TOKEN", "API_KEY", "TOKEN")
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


def _normalize_select(
    select: str | Iterable[str] | None,
    col_map: dict[str, str],
) -> str | None:
    if select is None:
        return None
    raw_items = select.split(",") if isinstance(select, str) else select
    cols = [col_map.get(c.strip().lower(), c.strip()) for c in raw_items if str(c).strip()]
    return ",".join(dict.fromkeys(cols)) if cols else None


def _build_params(
    endpoint_info: EndpointInfo | None,
    filters: dict[str, Any],
    *,
    limit: int,
    offset: int,
    paginate: bool,
    select: str | Iterable[str] | None = None,
) -> list[tuple[str, str]]:
    col_map = {c.lower(): c for c in endpoint_info.columns} if endpoint_info else {}
    params: list[tuple[str, str]] = []
    if sel := _normalize_select(select, col_map):
        params.append(("select", sel))
    params.extend([("limit", str(limit)), ("offset", str(offset))])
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
    columnas y paginación determinística de PostgREST (superando el límite de
    1.000 filas por request cuando se pide ``all_pages=True`` o ``limit > 1000``).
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
        """Lista los 24 endpoints oficiales disponibles."""
        return list_endpoints()

    def _resolve_path(self, endpoint: str) -> tuple[str, EndpointInfo | None]:
        cleaned = endpoint.strip()
        if not cleaned:
            raise ValueError("'endpoint' no puede estar vacío.")
        info = resolve_endpoint(cleaned)
        return (info.path if info else f"/{cleaned.lstrip('/')}"), info

    def count(self, endpoint: str, **filters: Any) -> int:
        """Devuelve la cantidad total de filas que cumplen el filtro sin descargar la tabla."""
        path, info = self._resolve_path(endpoint)
        params = _build_params(info, filters, limit=1, offset=0, paginate=False)
        rows, total = self._request_page(path, params=params, exact_count=True)
        return total if total is not None else len(rows)

    def get(
        self,
        endpoint: str,
        *,
        select: str | Iterable[str] | None = None,
        limit: int | None = MAX_PAGE_SIZE,
        offset: int = 0,
        all_pages: bool = False,
        **filters: Any,
    ) -> pd.DataFrame:
        """Consulta un endpoint del INDEC y devuelve un ``DataFrame``.

        - Por defecto trae hasta 1.000 filas (1 request) para evitar descargas
          accidentales en tablas de cientos de miles de registros.
        - Si pasás ``all_pages=True`` (o ``limit=None``), pagina automáticamente
          todas las filas que coincidan usando la clave de paginación oficial.
        - Si pasás ``limit > 1000``, pagina automáticamente en bloques de 1.000
          hasta completar la cantidad pedida.
        - Con ``select`` podés pedir solo las columnas necesarias al servidor.
        """
        if offset < 0:
            raise ValueError(f"'offset' no puede ser negativo ({offset}).")
        if not all_pages and limit is not None and limit < 1:
            raise ValueError(f"'limit' debe ser mayor o igual a 1 ({limit}).")

        path, info = self._resolve_path(endpoint)
        target = None if (all_pages or limit is None) else limit

        if target is not None and target <= MAX_PAGE_SIZE:
            params = _build_params(info, filters, limit=target, offset=offset, paginate=False, select=select)
            rows, _ = self._request_page(path, params=params, exact_count=False)
            return pd.DataFrame(rows)

        rows = self._paginate(path, info, filters, target=target, offset=offset, select=select)
        return pd.DataFrame(rows)

    def _paginate(
        self,
        path: str,
        info: EndpointInfo | None,
        filters: dict[str, Any],
        *,
        target: int | None,
        offset: int,
        select: str | Iterable[str] | None,
    ) -> list[dict[str, Any]]:
        all_rows: list[dict[str, Any]] = []
        current_offset = offset
        total: int | None = None
        first = True
        while True:
            remaining = None if target is None else target - len(all_rows)
            if remaining is not None and remaining <= 0:
                break
            chunk = MAX_PAGE_SIZE if remaining is None else min(MAX_PAGE_SIZE, remaining)
            params = _build_params(info, filters, limit=chunk, offset=current_offset, paginate=True, select=select)
            rows, page_total = self._request_page(path, params=params, exact_count=first)
            first = False
            if page_total is not None:
                total = page_total
            all_rows.extend(rows)
            if len(rows) < chunk or (total is not None and current_offset + len(rows) >= total):
                break
            current_offset += len(rows)
        return all_rows

    # Métodos cortos para los 24 endpoints oficiales
    def get_autoservicios(self, *, select: str | Iterable[str] | None = None, limit: int | None = MAX_PAGE_SIZE, offset: int = 0, all_pages: bool = False, **filters: Any) -> pd.DataFrame:
        return self.get("encuesta_autoservicios", select=select, limit=limit, offset=offset, all_pages=all_pages, **filters)

    def get_centros_compras(self, *, select: str | Iterable[str] | None = None, limit: int | None = MAX_PAGE_SIZE, offset: int = 0, all_pages: bool = False, **filters: Any) -> pd.DataFrame:
        return self.get("centros_compras", select=select, limit=limit, offset=offset, all_pages=all_pages, **filters)

    def get_electrodomesticos(self, *, select: str | Iterable[str] | None = None, limit: int | None = MAX_PAGE_SIZE, offset: int = 0, all_pages: bool = False, **filters: Any) -> pd.DataFrame:
        return self.get("encuesta_electrodomesticos", select=select, limit=limit, offset=offset, all_pages=all_pages, **filters)

    def get_supermercados(self, *, select: str | Iterable[str] | None = None, limit: int | None = MAX_PAGE_SIZE, offset: int = 0, all_pages: bool = False, **filters: Any) -> pd.DataFrame:
        return self.get("encuesta_supermercados", select=select, limit=limit, offset=offset, all_pages=all_pages, **filters)

    def get_etn_comercio(self, *, select: str | Iterable[str] | None = None, limit: int | None = MAX_PAGE_SIZE, offset: int = 0, all_pages: bool = False, **filters: Any) -> pd.DataFrame:
        return self.get("etn_comercio", select=select, limit=limit, offset=offset, all_pages=all_pages, **filters)

    def get_ipi_manufacturero(self, *, select: str | Iterable[str] | None = None, limit: int | None = MAX_PAGE_SIZE, offset: int = 0, all_pages: bool = False, **filters: Any) -> pd.DataFrame:
        return self.get("ipi_manufacturero", select=select, limit=limit, offset=offset, all_pages=all_pages, **filters)

    def get_ipi_minero(self, *, select: str | Iterable[str] | None = None, limit: int | None = MAX_PAGE_SIZE, offset: int = 0, all_pages: bool = False, **filters: Any) -> pd.DataFrame:
        return self.get("ipi_minero", select=select, limit=limit, offset=offset, all_pages=all_pages, **filters)

    def get_poblacion_departamento(self, *, select: str | Iterable[str] | None = None, limit: int | None = MAX_PAGE_SIZE, offset: int = 0, all_pages: bool = False, **filters: Any) -> pd.DataFrame:
        return self.get("estimaciones_poblacion_departamento_2022_2035", select=select, limit=limit, offset=offset, all_pages=all_pages, **filters)

    def get_poblacion_jurisdiccion(self, *, select: str | Iterable[str] | None = None, limit: int | None = MAX_PAGE_SIZE, offset: int = 0, all_pages: bool = False, **filters: Any) -> pd.DataFrame:
        return self.get("proyecciones_poblacion_jurisdiccion_2022_2040", select=select, limit=limit, offset=offset, all_pages=all_pages, **filters)

    def get_poblacion_nacional(self, *, select: str | Iterable[str] | None = None, limit: int | None = MAX_PAGE_SIZE, offset: int = 0, all_pages: bool = False, **filters: Any) -> pd.DataFrame:
        return self.get("proyecciones_poblacion_nacional_2022_2040", select=select, limit=limit, offset=offset, all_pages=all_pages, **filters)

    def get_ipc(self, *, select: str | Iterable[str] | None = None, limit: int | None = MAX_PAGE_SIZE, offset: int = 0, all_pages: bool = False, **filters: Any) -> pd.DataFrame:
        return self.get("ipc_nacional", select=select, limit=limit, offset=offset, all_pages=all_pages, **filters)

    def get_canastas_cba_cbt(self, *, select: str | Iterable[str] | None = None, limit: int | None = MAX_PAGE_SIZE, offset: int = 0, all_pages: bool = False, **filters: Any) -> pd.DataFrame:
        return self.get("valorizacion_canastas_cba_cbt", select=select, limit=limit, offset=offset, all_pages=all_pages, **filters)

    def get_salarios(self, *, select: str | Iterable[str] | None = None, limit: int | None = MAX_PAGE_SIZE, offset: int = 0, all_pages: bool = False, **filters: Any) -> pd.DataFrame:
        return self.get("indice_salarios", select=select, limit=limit, offset=offset, all_pages=all_pages, **filters)

    def get_icc(self, *, select: str | Iterable[str] | None = None, limit: int | None = MAX_PAGE_SIZE, offset: int = 0, all_pages: bool = False, **filters: Any) -> pd.DataFrame:
        return self.get("icc_precios_construccion", select=select, limit=limit, offset=offset, all_pages=all_pages, **filters)

    def get_obras_publicas(self, *, select: str | Iterable[str] | None = None, limit: int | None = MAX_PAGE_SIZE, offset: int = 0, all_pages: bool = False, **filters: Any) -> pd.DataFrame:
        return self.get("redeterminacion_precios_contratos_obras_publicas", select=select, limit=limit, offset=offset, all_pages=all_pages, **filters)

    def get_sipm(self, *, select: str | Iterable[str] | None = None, limit: int | None = MAX_PAGE_SIZE, offset: int = 0, all_pages: bool = False, **filters: Any) -> pd.DataFrame:
        return self.get("sipm_precios_mayoristas", select=select, limit=limit, offset=offset, all_pages=all_pages, **filters)

    def get_emae(self, *, select: str | Iterable[str] | None = None, limit: int | None = MAX_PAGE_SIZE, offset: int = 0, all_pages: bool = False, **filters: Any) -> pd.DataFrame:
        return self.get("estimador-mensual-de-actividad-economica-nivel-general", select=select, limit=limit, offset=offset, all_pages=all_pages, **filters)

    def get_emae_sectores(self, *, select: str | Iterable[str] | None = None, limit: int | None = MAX_PAGE_SIZE, offset: int = 0, all_pages: bool = False, **filters: Any) -> pd.DataFrame:
        return self.get("estimador-mensual-de-actividad-economica-sectores", select=select, limit=limit, offset=offset, all_pages=all_pages, **filters)

    def get_pobreza(self, *, select: str | Iterable[str] | None = None, limit: int | None = MAX_PAGE_SIZE, offset: int = 0, all_pages: bool = False, **filters: Any) -> pd.DataFrame:
        return self.get("pobreza_eph", select=select, limit=limit, offset=offset, all_pages=all_pages, **filters)

    def get_mercado_trabajo(self, *, select: str | Iterable[str] | None = None, limit: int | None = MAX_PAGE_SIZE, offset: int = 0, all_pages: bool = False, **filters: Any) -> pd.DataFrame:
        return self.get("mercado_trabajo_eph", select=select, limit=limit, offset=offset, all_pages=all_pages, **filters)

    def get_canasta_crianza(self, *, select: str | Iterable[str] | None = None, limit: int | None = MAX_PAGE_SIZE, offset: int = 0, all_pages: bool = False, **filters: Any) -> pd.DataFrame:
        return self.get("canasta-crianza", select=select, limit=limit, offset=offset, all_pages=all_pages, **filters)

    def get_comex_nomenclaturas(self, *, select: str | Iterable[str] | None = None, limit: int | None = MAX_PAGE_SIZE, offset: int = 0, all_pages: bool = False, **filters: Any) -> pd.DataFrame:
        return self.get("comercio_exterior_nomenclaturas", select=select, limit=limit, offset=offset, all_pages=all_pages, **filters)

    def get_exportaciones(self, *, select: str | Iterable[str] | None = None, limit: int | None = MAX_PAGE_SIZE, offset: int = 0, all_pages: bool = False, **filters: Any) -> pd.DataFrame:
        return self.get("comercio_exterior_exportacion_bienes", select=select, limit=limit, offset=offset, all_pages=all_pages, **filters)

    def get_importaciones(self, *, select: str | Iterable[str] | None = None, limit: int | None = MAX_PAGE_SIZE, offset: int = 0, all_pages: bool = False, **filters: Any) -> pd.DataFrame:
        return self.get("comercio_exterior_importacion_bienes", select=select, limit=limit, offset=offset, all_pages=all_pages, **filters)

    def _request_page(
        self,
        path: str,
        *,
        params: Iterable[tuple[str, str]],
        exact_count: bool,
    ) -> tuple[list[dict[str, Any]], int | None]:
        if not self.token:
            raise IndecAuthError(
                "No se configuró un token JWT. Páselo como IndecClient(token='...') o defina INDEC_API_TOKEN / TOKEN."
            )
        headers = {
            "Authorization": f"Bearer {self.token}",
            "Accept": "application/json",
            "User-Agent": f"pyindec/{__version__}",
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
