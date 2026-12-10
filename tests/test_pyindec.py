"""Suite de tests unitarios para pyindec."""

from __future__ import annotations

import json
import unittest
from unittest.mock import MagicMock

import pandas as pd
import requests

from pyindec import (
    ENDPOINTS,
    IndecAPIError,
    IndecAuthError,
    IndecClient,
    list_endpoints,
)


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
            client.get("ipc")

    def test_auth_bearer_prefix_stripped(self) -> None:
        client = IndecClient(token="Bearer my-secret-jwt", session=self.session)
        self.assertEqual(client.token, "my-secret-jwt")

    def test_get_with_scalar_list_and_raw_postgrest_filters(self) -> None:
        sample = [{"periodo": "202401", "region": "GBA", "valor": 20.6}]
        self.session.get.return_value = _mock_response(sample)

        df = self.client.get(
            "ipc",
            limit=50,
            offset=10,
            region=["GBA", "Nacional"],
            anio="gte.2024",
            codigo="0",
            observaciones=None,
        )

        self.assertIsInstance(df, pd.DataFrame)
        self.assertEqual(len(df), 1)
        self.assertEqual(df.iloc[0]["valor"], 20.6)

        url = self.session.get.call_args[0][0]
        params = self.session.get.call_args[1]["params"]
        self.assertEqual(url, "https://api.indec.gob.ar/v1/ipc_nacional")
        self.assertEqual(
            params,
            [
                ("limit", "50"),
                ("offset", "10"),
                ("region", "in.(GBA,Nacional)"),
                ("anio", "gte.2024"),
                ("codigo", "eq.0"),
            ],
        )

    def test_column_case_normalization(self) -> None:
        self.session.get.return_value = _mock_response([{"Anio": 2024, "valor_FOB": 1000}])

        self.client.get("exportaciones", limit=5, anio=2024, peso_neto="gt.0")

        params = self.session.get.call_args[1]["params"]
        self.assertIn(("Anio", "eq.2024"), params)
        self.assertIn(("Peso_Neto", "gt.0"), params)

    def test_auto_pagination_fetches_all_pages_with_pagination_key(self) -> None:
        page1 = [{"Periodo": f"2024{i:04d}"} for i in range(1000)]
        page2 = [{"Periodo": "20250001"}]
        self.session.get.side_effect = [
            _mock_response(page1, status_code=206, headers={"Content-Range": "0-999/1001"}),
            _mock_response(page2, status_code=206, headers={"Content-Range": "1000-1000/1001"}),
        ]

        df = self.client.get("canasta_crianza")

        self.assertEqual(len(df), 1001)
        self.assertEqual(self.session.get.call_count, 2)

        first_call = self.session.get.call_args_list[0][1]
        self.assertEqual(first_call["headers"].get("Prefer"), "count=exact")
        self.assertIn(("order", "Periodo"), first_call["params"])
        self.assertIn(("offset", "0"), first_call["params"])

        second_call = self.session.get.call_args_list[1][1]
        self.assertNotIn("Prefer", second_call["headers"])
        self.assertIn(("offset", "1000"), second_call["params"])

    def test_all_19_short_methods_and_aliases_dispatch_correctly(self) -> None:
        self.session.get.return_value = _mock_response([{"ok": 1}])
        self.assertEqual(len(ENDPOINTS), 19)

        for raw_name, info in ENDPOINTS.items():
            method = getattr(self.client.get, info.short_name)
            df = method(limit=1)
            self.assertEqual(len(df), 1)
            self.assertEqual(self.session.get.call_args[0][0], f"https://api.indec.gob.ar/v1/{raw_name}")

            for alias in info.aliases:
                df = self.client.get(alias, limit=1)
                self.assertEqual(len(df), 1)
                self.assertEqual(self.session.get.call_args[0][0], f"https://api.indec.gob.ar/v1/{raw_name}")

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
            self.client.get("ipc", limit=0)
        with self.assertRaises(ValueError):
            self.client.get("ipc", limit=1001)
        with self.assertRaises(ValueError):
            self.client.get("ipc", offset=-1)
        with self.assertRaises(ValueError):
            self.client.get("ipc", limit=5, region=[])

    def test_error_handling(self) -> None:
        err_payload = {
            "code": "PGRST100",
            "message": "failed to parse filter",
            "details": "unexpected token",
            "hint": "Use eq.2024",
        }
        self.session.get.return_value = _mock_response(err_payload, status_code=400)
        with self.assertRaises(IndecAPIError) as ctx:
            self.client.get("ipc", limit=1, anio=2024)
        self.assertEqual(ctx.exception.status_code, 400)
        self.assertEqual(ctx.exception.code, "PGRST100")
        self.assertEqual(ctx.exception.hint, "Use eq.2024")

        self.session.get.return_value = _mock_response({"message": "Invalid JWT"}, status_code=401)
        with self.assertRaises(IndecAuthError):
            self.client.get("ipc", limit=1)

    def test_list_endpoints(self) -> None:
        df = list_endpoints()
        self.assertIsInstance(df, pd.DataFrame)
        self.assertEqual(len(df), 19)
        self.assertEqual(list(df.columns), ["metodo", "endpoint", "resumen", "columnas", "metodologia_url"])
        self.assertEqual(len(self.client.endpoints()), 19)


if __name__ == "__main__":
    unittest.main()
