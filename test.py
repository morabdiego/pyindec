"""Script de prueba en vivo contra la API del INDEC usando INDEC_API_TOKEN / API_KEY de .env."""

from __future__ import annotations

import pandas as pd

from pyindec import IndecAPIError, IndecClient, list_endpoints


def main() -> None:
    pd.set_option("display.max_columns", 10)
    pd.set_option("display.width", 120)

    with IndecClient() as client:
        print("Endpoints disponibles:")
        print(list_endpoints()[["metodo", "endpoint"]].to_string(index=False))

        print("\nIPC nacional (muestra 5 filas desde 2024):")
        df_ipc = client.get.ipc(anio="gte.2024", limit=5)
        print(df_ipc[["periodo", "region", "descripcion", "valor"]])

        print("\nPobreza EPH (muestra 5 filas):")
        df_pobreza = client.get.pobreza(anio="gte.2023", limit=5)
        print(df_pobreza[["periodo", "area_geografica_nom", "tasa_pobreza_personas"]])

        print("\nExportaciones 2024 (normalización de 'anio' -> 'Anio'):")
        df_expo = client.get.exportaciones(anio=2024, limit=5)
        print(df_expo[["Periodo", "pais_cod", "rubro_cod", "valor_FOB"]])

        try:
            client.get.ipc(columna_inexistente=123, limit=1)
        except IndecAPIError as err:
            print(f"\nError esperado capturado (HTTP {err.status_code}): {err.message}")


if __name__ == "__main__":
    main()
