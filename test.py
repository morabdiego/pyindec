"""Prueba en vivo contra la API del INDEC usando TOKEN / INDEC_API_TOKEN de .env."""

from __future__ import annotations

import pandas as pd

from pyindec import IndecAPIError, IndecClient, list_endpoints


def main() -> None:
    pd.set_option("display.max_columns", 10)
    pd.set_option("display.width", 120)

    with IndecClient() as client:
        print("1. Catálogo offline (método y frecuencia):")
        print(list_endpoints()[["metodo", "frecuencia", "endpoint"]].to_string(index=False))

        print("\n2. Mensual >1000 filas con all_pages=True — EMAE completo:")
        df_emae = client.get_emae(all_pages=True)
        print(f"   EMAE filas={len(df_emae)} | rango={df_emae['periodo'].min()}..{df_emae['periodo'].max()}")

        print("\n3. Conteo previo + mensual >1000 filas con select y all_pages=True — IPC 2025-01:")
        total_ipc_2025 = client.count("ipc", anio=2025)
        df_ipc_mes = client.get_ipc(
            select=["periodo", "region", "descripcion", "valor"],
            anio=2025,
            mes=1,
            all_pages=True,
        )
        print(
            f"   IPC anio=2025 total={total_ipc_2025} | 2025-01 filas={len(df_ipc_mes)} "
            f"| cols={list(df_ipc_mes.columns)}"
        )

        print("\n4. Mensual con limit > 1000 (paginación parcial) — IPC 2025 limit=1500:")
        df_ipc_1500 = client.get_ipc(anio=2025, limit=1500)
        print(f"   IPC 2025 limit=1500 -> filas={len(df_ipc_1500)}")

        print("\n5. Mensual con normalización de mayúsculas — Exportaciones 2025-01 (all_pages=True):")
        df_expo = client.get_exportaciones(anio=2025, mes=1, all_pages=True)
        print(f"   Exportaciones 2025-01 filas={len(df_expo)} | valor_FOB total={df_expo['valor_FOB'].sum():,.0f}")

        print("\n6. Nuevos endpoints de Comercio y Servicios (electrodomésticos y ETN comercio):")
        total_elec = client.count("electrodomesticos")
        df_elec = client.get_electrodomesticos(anio=2025, mes=1, limit=5)
        total_etn = client.count("etn_comercio")
        df_etn = client.get_etn_comercio(
            select=["periodo", "tipo_de_indicador_descripcion", "valor"],
            cuadro_web="1",
            anio=2025,
            limit=5,
        )
        print(f"   Electrodomésticos total={total_elec} | muestra 2025-01={len(df_elec)} filas")
        print(f"   ETN Comercio total={total_etn} | muestra cuadro 1 2025={len(df_etn)} filas")

        print("\n7. Semestral, trimestral, anual y referencia:")
        df_pob = client.get_pobreza()
        df_mt = client.get_mercado_trabajo()
        df_cc = client.get_canasta_crianza()
        df_pob_nac = client.get_poblacion_nacional(fecha=2025)
        df_nom = client.get_comex_nomenclaturas(nombre_columna="rubro_cod")
        print(f"   Pobreza (semestral): {len(df_pob)} filas ({df_pob['periodo'].min()}..{df_pob['periodo'].max()})")
        print(f"   Mercado trabajo (trimestral): {len(df_mt)} filas ({df_mt['periodo'].min()}..{df_mt['periodo'].max()})")
        print(f"   Canasta crianza (mensual): {len(df_cc)} filas ({df_cc['Periodo'].min()}..{df_cc['Periodo'].max()})")
        print(f"   Población nacional 2025 (anual): {len(df_pob_nac)} filas")
        print(f"   Comex nomenclaturas rubro_cod (referencia): {len(df_nom)} filas")

        print("\n8. Error PostgREST esperado (columna inexistente):")
        try:
            client.get_ipc(columna_inexistente=123, limit=1)
        except IndecAPIError as err:
            print(f"   Capturado HTTP {err.status_code} ({err.code}): {err.message}")


if __name__ == "__main__":
    main()
