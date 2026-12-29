"""Suite de tests unitarios para pyindec."""

from __future__ import annotations

import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import MagicMock

import pandas as pd
import requests

import pyindec
from pyindec import (
    ENDPOINTS,
    IndecAPIError,
    IndecAuthError,
    IndecClient,
    list_endpoints,
)
from pyindec.client import _load_dotenv_token


def _mock_response(
    data: list | dict,
    *,
    status_code: int = 200,
    headers: dict[str, str] | None = None,
    url: str = "https://api.indec.gob.ar/v1/ipc_nacional",
) -> requests.Response:
    resp = requests.Response()
    resp.status_code = status_code
    resp.url = url
    resp._content = json.dumps(data).encode("utf-8")
    if headers:
        resp.headers.update(headers)
    return resp


class TestPyIndec(unittest.TestCase):
    def setUp(self) -> None:
        self.session = MagicMock(spec=requests.Session)
        self.client = IndecClient(token="test-jwt-token", session=self.session)

    def test_auth_missing_token_raises(self) -> None:
        client = IndecClient(token=None, session=self.session, load_dotenv=False)
        with self.assertRaises(IndecAuthError):
            client.get_ipc()

    def test_auth_bearer_prefix_stripped(self) -> None:
        client = IndecClient(token="Bearer my-secret-jwt", session=self.session)
        self.assertEqual(client.token, "my-secret-jwt")

    def test_dotenv_supports_token_key(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            env_path = Path(tmp) / ".env"
            env_path.write_text("# comment\nTOKEN=secret-from-dotenv\n", encoding="utf-8")
            self.assertEqual(_load_dotenv_token(env_path), "secret-from-dotenv")

    def test_default_single_page_with_monthly_and_raw_filters(self) -> None:
        sample = [
            {"periodo": "202501", "anio": 2025, "mes": 1, "region": "GBA", "valor": 2.2, "valor_null": None},
        ]
        self.session.get.return_value = _mock_response(sample)

        df = self.client.get_ipc(
            limit=50,
            offset=10,
            region=["GBA", "Nacional"],
            anio="gte.2025",
            mes=1,
            codigo="0",
            observaciones=None,
        )

        self.assertIsInstance(df, pd.DataFrame)
        self.assertEqual(len(df), 1)
        self.assertEqual(df.iloc[0]["valor"], 2.2)

        url = self.session.get.call_args[0][0]
        params = self.session.get.call_args[1]["params"]
        self.assertEqual(url, "https://api.indec.gob.ar/v1/ipc_nacional")
        self.assertEqual(
            params,
            [
                ("limit", "50"),
                ("offset", "10"),
                ("region", "in.(GBA,Nacional)"),
                ("anio", "gte.2025"),
                ("mes", "eq.1"),
                ("codigo", "eq.0"),
            ],
        )

    def test_select_normalizes_columns_and_deduplicates(self) -> None:
        self.session.get.return_value = _mock_response([{"Anio": 2025, "Peso_Neto": 50}])

        self.client.get_exportaciones(select=["anio", "peso_neto", "Anio"], limit=5, anio=2025)
        params = self.session.get.call_args[1]["params"]
        self.assertEqual(params[0], ("select", "Anio,Peso_Neto"))

        self.client.get_ipc(select="periodo, valor", limit=5)
        params_str = self.session.get.call_args[1]["params"]
        self.assertEqual(params_str[0], ("select", "periodo,valor"))

    def test_count_uses_prefer_exact_count(self) -> None:
        self.session.get.return_value = _mock_response(
            [{"periodo": "202501"}],
            status_code=206,
            headers={"Content-Range": "0-0/24576"},
        )

        total = self.client.count("ipc", anio=2025)

        self.assertEqual(total, 24576)
        call_kwargs = self.session.get.call_args[1]
        self.assertEqual(call_kwargs["headers"].get("Prefer"), "count=exact")
        self.assertEqual(call_kwargs["params"], [("limit", "1"), ("offset", "0"), ("anio", "eq.2025")])

    def test_column_case_normalization_on_monthly_comex(self) -> None:
        self.session.get.return_value = _mock_response(
            [{"Anio": 2025, "Mes": 1, "Periodo": "202501", "valor_FOB": 1000, "Peso_Neto": 50}]
        )

        self.client.get_exportaciones(limit=5, anio=2025, mes=1, peso_neto="gt.0")

        params = self.session.get.call_args[1]["params"]
        self.assertIn(("Anio", "eq.2025"), params)
        self.assertIn(("Mes", "eq.1"), params)
        self.assertIn(("Peso_Neto", "gt.0"), params)

    def test_all_pages_paginates_past_1000_rows_with_pagination_key(self) -> None:
        # Simulates a real single month of IPC (~2048 rows across 3 pages)
        page1 = [{"periodo": "202501", "valor": float(i)} for i in range(1000)]
        page2 = [{"periodo": "202501", "valor": float(i)} for i in range(1000, 2000)]
        page3 = [{"periodo": "202501", "valor": float(i)} for i in range(2000, 2048)]
        self.session.get.side_effect = [
            _mock_response(page1, status_code=206, headers={"Content-Range": "0-999/2048"}),
            _mock_response(page2, status_code=206, headers={"Content-Range": "1000-1999/2048"}),
            _mock_response(page3, status_code=206, headers={"Content-Range": "2000-2047/2048"}),
        ]

        df = self.client.get_ipc(anio=2025, mes=1, all_pages=True)

        self.assertEqual(len(df), 2048)
        self.assertEqual(self.session.get.call_count, 3)

        first_call = self.session.get.call_args_list[0][1]
        self.assertEqual(first_call["headers"].get("Prefer"), "count=exact")
        self.assertIn(("offset", "0"), first_call["params"])
        self.assertTrue(any(k == "order" for k, _ in first_call["params"]))

        third_call = self.session.get.call_args_list[2][1]
        self.assertNotIn("Prefer", third_call["headers"])
        self.assertIn(("offset", "2000"), third_call["params"])

    def test_limit_over_1000_paginates_up_to_requested_limit(self) -> None:
        page1 = [{"periodo": "202501", "valor": float(i)} for i in range(1000)]
        page2 = [{"periodo": "202501", "valor": float(i)} for i in range(1000, 1500)]
        self.session.get.side_effect = [
            _mock_response(page1, status_code=206, headers={"Content-Range": "0-999/24576"}),
            _mock_response(page2, status_code=206, headers={"Content-Range": "1000-1499/24576"}),
        ]

        df = self.client.get_ipc(anio=2025, limit=1500)

        self.assertEqual(len(df), 1500)
        self.assertEqual(self.session.get.call_count, 2)
        self.assertIn(("limit", "1000"), self.session.get.call_args_list[0][1]["params"])
        self.assertIn(("limit", "500"), self.session.get.call_args_list[1][1]["params"])
        self.assertIn(("offset", "1000"), self.session.get.call_args_list[1][1]["params"])

    def test_all_24_get_methods_and_aliases_dispatch_correctly(self) -> None:
        self.session.get.return_value = _mock_response([{"ok": 1}])
        self.assertEqual(len(ENDPOINTS), 24)

        for raw_name, info in ENDPOINTS.items():
            method = getattr(self.client, f"get_{info.short_name}")
            df = method(limit=1)
            self.assertEqual(len(df), 1)
            self.assertEqual(self.session.get.call_args[0][0], f"https://api.indec.gob.ar/v1/{raw_name}")

            for alias in info.aliases:
                df = self.client.get(alias, limit=1)
                self.assertEqual(len(df), 1)
                self.assertEqual(self.session.get.call_args[0][0], f"https://api.indec.gob.ar/v1/{raw_name}")

    def test_new_comercio_endpoints_methods_and_pagination_keys(self) -> None:
        self.session.get.return_value = _mock_response([{"ok": 1}])

        for method_name, expected_path in (
            ("get_autoservicios", "/encuesta_autoservicios"),
            ("get_centros_compras", "/centros_compras"),
            ("get_supermercados", "/encuesta_supermercados"),
        ):
            getattr(self.client, method_name)(limit=1)
            self.assertEqual(self.session.get.call_args[0][0], f"https://api.indec.gob.ar/v1{expected_path}")

        self.assertIn("tipo_de_comprobante", ENDPOINTS["encuesta_autoservicios"].pagination_key)
        self.assertIn("rubro", ENDPOINTS["centros_compras"].pagination_key)
        self.assertIn("jurisdiccion_cod", ENDPOINTS["encuesta_supermercados"].columns)

    def test_user_agent_matches_package_version(self) -> None:
        self.session.get.return_value = _mock_response([{"ok": 1}])
        self.client.get_ipc(limit=1)
        headers = self.session.get.call_args[1]["headers"]
        self.assertEqual(pyindec.__version__, "0.4.0")
        self.assertEqual(headers["User-Agent"], f"pyindec/{pyindec.__version__}")

    def test_unlisted_endpoint_passthrough(self) -> None:
        self.session.get.return_value = _mock_response([{"x": 1}])
        df = self.client.get("nuevo_endpoint_futuro", limit=1)
        self.assertEqual(len(df), 1)
        self.assertEqual(
            self.session.get.call_args[0][0],
            "https://api.indec.gob.ar/v1/nuevo_endpoint_futuro",
        )

    def test_input_validation_boundaries(self) -> None:
        with self.assertRaises(ValueError):
            self.client.get("   ")
        with self.assertRaises(ValueError):
            self.client.count("")
        with self.assertRaises(ValueError):
            self.client.get_ipc(limit=0)
        with self.assertRaises(ValueError):
            self.client.get_ipc(offset=-1)
        with self.assertRaises(ValueError):
            self.client.get_ipc(limit=5, region=[])

    def test_error_handling(self) -> None:
        err_payload = {
            "code": "42703",
            "message": "column ipc_nacional.columna_inexistente does not exist",
            "details": None,
            "hint": None,
        }
        self.session.get.return_value = _mock_response(err_payload, status_code=400)
        with self.assertRaises(IndecAPIError) as ctx:
            self.client.get_ipc(limit=1, columna_inexistente=123)
        self.assertEqual(ctx.exception.status_code, 400)
        self.assertEqual(ctx.exception.code, "42703")

        self.session.get.return_value = _mock_response({"message": "Invalid JWT"}, status_code=401)
        with self.assertRaises(IndecAuthError):
            self.client.get_ipc(limit=1)

    def test_list_endpoints(self) -> None:
        df = list_endpoints()
        self.assertIsInstance(df, pd.DataFrame)
        self.assertEqual(len(df), 24)
        self.assertEqual(
            list(df.columns),
            ["metodo", "endpoint", "frecuencia", "resumen", "columnas", "metodologia_url"],
        )
        self.assertEqual(len(self.client.endpoints()), 24)
        self.assertEqual((df["frecuencia"] == "mensual").sum(), 18)


if __name__ == "__main__":
    unittest.main()
