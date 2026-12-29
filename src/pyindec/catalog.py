"""Catálogo compacto de los 24 endpoints oficiales de la API del INDEC."""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd


@dataclass(frozen=True, slots=True)
class EndpointInfo:
    """Metadatos mínimos de un endpoint para paginación estable y normalización de columnas."""

    path: str
    name: str
    short_name: str
    frequency: str
    aliases: tuple[str, ...]
    summary: str
    pagination_key: tuple[str, ...]
    columns: tuple[str, ...]
    methodology_url: str | None = None


_RAW_CATALOG: tuple[tuple[str, str, str, str, tuple[str, ...], tuple[str, ...], str | None, str], ...] = (
    ("encuesta_autoservicios", "autoservicios", "mensual", "Encuesta de Autoservicios Mayoristas", ("autoservicios_mayoristas",), ("cuadro_web", "periodo", "tipo_de_indicador", "tipo_de_indicador_descripcion", "area_geografica_nom", "serie", "tipo_de_precios", "grupo_de_articulos", "canal_de_venta", "medio_de_pago", "tipo_de_comprobante", "unidad_de_medida"), "https://www.indec.gob.ar/ftp/cuadros/economia/metodologia30_supermercados_mayoristas.pdf", "cuadro_web periodo anio mes tipo_de_indicador tipo_de_indicador_descripcion area_geografica_nom serie tipo_de_precios grupo_de_articulos canal_de_venta medio_de_pago tipo_de_comprobante unidad_de_medida valor"),
    ("centros_compras", "centros_compras", "mensual", "Encuesta de Centros de Compras", ("shoppings", "encuesta_centros_compras"), ("cuadro_web", "periodo", "tipo_de_indicador", "tipo_de_indicador_descripcion", "area_geografica_nom", "serie", "tipo_de_precios", "rubro", "unidad_de_medida"), "https://www.indec.gob.ar/ftp/cuadros/economia/metodologia_centros_compras.pdf", "cuadro_web periodo anio mes tipo_de_indicador tipo_de_indicador_descripcion area_geografica_nom serie tipo_de_precios rubro unidad_de_medida valor"),
    ("encuesta_electrodomesticos", "electrodomesticos", "mensual", "Encuesta de Electrodomésticos y Artículos para el Hogar", (), ("cuadro_web", "periodo", "tipo_de_indicador", "tipo_de_indicador_descripcion", "area_geografica_nom", "tipo_de_precios", "grupo_de_articulos", "articulo", "canal_de_venta", "medio_de_pago", "unidad_de_medida"), "https://www.indec.gob.ar/ftp/cuadros/economia/metodologia_electro_2018.pdf", "cuadro_web periodo anio mes tipo_de_indicador tipo_de_indicador_descripcion area_geografica_nom tipo_de_precios grupo_de_articulos articulo canal_de_venta medio_de_pago unidad_de_medida valor"),
    ("encuesta_supermercados", "supermercados", "mensual", "Encuesta de Supermercados", (), ("cuadro_web", "periodo", "tipo_de_indicador", "tipo_de_indicador_descripcion", "jurisdiccion_nom", "serie", "tipo_de_precios", "grupo_de_articulos", "canal_de_venta", "medio_de_pago", "unidad_de_medida"), "https://www.indec.gob.ar/ftp/cuadros/economia/metodologia30_supermercados_mayoristas.pdf", "cuadro_web periodo anio mes tipo_de_indicador tipo_de_indicador_descripcion jurisdiccion_nom jurisdiccion_cod serie tipo_de_precios grupo_de_articulos canal_de_venta medio_de_pago unidad_de_medida valor"),
    ("etn_comercio", "etn_comercio", "mensual", "Encuesta de Tendencia de Negocios. Comercio", ("tendencia_negocios", "confianza_empresarial"), ("cuadro_web", "periodo", "periodo_referencia", "tipo_de_indicador", "tipo_de_indicador_descripcion", "sector_encuestado", "pregunta_respondida", "respuesta_seleccionada", "unidad_de_medida"), "https://www.indec.gob.ar/ftp/cuadros/economia/metodologia_etn_sam.pdf", "cuadro_web periodo anio mes periodo_referencia tipo_de_indicador tipo_de_indicador_descripcion sector_encuestado pregunta_respondida respuesta_seleccionada unidad_de_medida valor"),
    ("ipi_manufacturero", "ipi_manufacturero", "mensual", "Índice de producción industrial manufacturero", ("manufacturero",), ("periodo", "indicador", "cuadro_web", "codigo_CLaNAE_2004", "descripcion", "serie", "tipo_de_indicador"), "https://www.indec.gob.ar/ftp/cuadros/economia/metodologia_ipi_manufacturero_2019.pdf", "periodo anio mes indicador cuadro_web codigo_CLaNAE_2004 descripcion serie tipo_de_indicador unidad_de_medida valor"),
    ("ipi_minero", "ipi_minero", "mensual", "Índice de producción industrial minero", ("minero",), ("periodo", "anio", "mes", "indicador", "cuadro_web", "codigo_ClaNAE_2010", "codigo_CPC_2_1", "serie", "descripcion", "tipo_de_indicador", "unidad_de_medida"), "https://www.indec.gob.ar/ftp/cuadros/economia/metodologia_ipi_minero.pdf", "periodo anio mes indicador cuadro_web codigo_ClaNAE_2010 codigo_CPC_2_1 serie descripcion tipo_de_indicador unidad_de_medida valor"),
    ("estimaciones_poblacion_departamento_2022_2035", "poblacion_departamento", "anual", "Estimaciones de población por departamento y sexo", (), ("departamento_cod", "sexo_cod", "fecha"), "https://www.indec.gob.ar/ftp/cuadros/publicaciones/estimaciones_departamentos_2022_2035.pdf", "jurisdiccion_cod jurisdiccion_nom departamento_cod departamento_nom rmba sexo_cod sexo_nom poblacion fecha"),
    ("proyecciones_poblacion_jurisdiccion_2022_2040", "poblacion_jurisdiccion", "anual", "Proyecciones de población por jurisdicción, sexo y edad", (), ("jurisdiccion_cod", "sexo_cod", "edad_cod", "fecha"), "https://www.indec.gob.ar/ftp/cuadros/publicaciones/proyecciones_jurisdicciones_2022_2040.pdf", "jurisdiccion_cod jurisdiccion_nom sexo_cod sexo_nom edad_cod edad_nom poblacion fecha"),
    ("proyecciones_poblacion_nacional_2022_2040", "poblacion_nacional", "anual", "Proyecciones nacionales de población por sexo y edad", (), ("edad", "sexo_cod", "fecha"), "https://www.indec.gob.ar/ftp/cuadros/publicaciones/proyecciones_nacionales_2022_2040.pdf", "edad sexo_cod sexo_nom poblacion fecha"),
    ("ipc_nacional", "ipc", "mensual", "Índice de Precios al Consumidor (IPC)", ("inflacion",), ("clasificador", "nivel", "codigo", "descripcion", "periodo", "anio", "mes", "indicador", "tipo_de_indicador", "tipo_de_indicador_descripcion", "region", "unidad_de_medida"), "https://www.indec.gob.ar/ftp/cuadros/economia/metodologia_ipc_nacional_2019.pdf", "clasificador nivel codigo descripcion periodo anio mes indicador tipo_de_indicador tipo_de_indicador_descripcion region unidad_de_medida valor observaciones"),
    ("valorizacion_canastas_cba_cbt", "canastas_cba_cbt", "mensual", "Valorización de las canastas básicas (CBA y CBT)", ("cba_cbt",), ("clasificador", "nivel", "codigo", "descripcion", "periodo", "anio", "mes", "indicador", "tipo_de_indicador", "tipo_de_indicador_descripcion", "region", "unidad_de_medida"), "https://www.indec.gob.ar/ftp/cuadros/sociedad/EPH_metodologia_22_pobreza.pdf", "clasificador nivel codigo descripcion periodo anio mes indicador tipo_de_indicador tipo_de_indicador_descripcion region unidad_de_medida valor observaciones"),
    ("indice_salarios", "salarios", "mensual", "Índice de salarios", (), ("clasificador", "nivel", "codigo", "descripcion", "periodo", "anio", "mes", "indicador", "tipo_de_indicador", "tipo_de_indicador_descripcion", "unidad_de_medida"), "https://www.indec.gob.ar/ftp/cuadros/sociedad/cvs_metodologia.pdf", "clasificador nivel codigo descripcion periodo anio mes indicador tipo_de_indicador tipo_de_indicador_descripcion unidad_de_medida valor observaciones"),
    ("icc_precios_construccion", "icc", "mensual", "Índice del costo de la construcción", ("costo_construccion",), ("indicador", "codigo_apertura", "codigo_CPC_1", "clasificador", "nivel", "descripcion", "periodo", "anio", "mes", "tipo_de_indicador", "tipo_de_indicador_descripcion", "region", "unidad_de_medida"), "https://www.indec.gob.ar/ftp/cuadros/economia/metodologia_icc.pdf", "indicador codigo_apertura codigo_CPC_1 clasificador nivel descripcion periodo anio mes tipo_de_indicador tipo_de_indicador_descripcion region unidad_de_medida valor observaciones"),
    ("redeterminacion_precios_contratos_obras_publicas", "obras_publicas", "mensual", "Redeterminación de precios de obras públicas", (), ("indicador", "operativo", "inciso", "descripcion_inciso", "codigo_apertura", "clasificador", "nivel", "descripcion", "origen", "periodo", "anio", "mes", "tipo_de_indicador", "tipo_de_indicador_descripcion", "region", "unidad_de_medida"), "https://www.indec.gob.ar/indec/web/Nivel4-Tema-3-5-112", "indicador operativo inciso descripcion_inciso codigo_apertura codigo_CPC_1 codigo_CIUU_3 clasificador nivel descripcion origen periodo anio mes tipo_de_indicador tipo_de_indicador_descripcion region unidad_de_medida valor observaciones"),
    ("sipm_precios_mayoristas", "sipm", "mensual", "Sistema de índices de precios mayoristas", ("precios_mayoristas",), ("operativo", "indicador", "clasificador", "nivel", "codigo_apertura", "descripcion", "periodo", "anio", "mes", "tipo_de_indicador", "tipo_de_indicador_descripcion", "region", "unidad_de_medida"), "https://www.indec.gob.ar/ftp/cuadros/economia/metodologia1_8_sipm.pdf", "operativo indicador clasificador nivel codigo_apertura descripcion periodo anio mes tipo_de_indicador tipo_de_indicador_descripcion region unidad_de_medida valor observaciones"),
    ("estimador-mensual-de-actividad-economica-nivel-general", "emae", "mensual", "Estimador mensual de actividad económica. Nivel general", ("emae_nivel_general",), ("tipo_de_indicador_descripcion", "anio", "mes", "periodo", "tipo_de_indicador"), "https://www.indec.gob.ar/ftp/cuadros/economia/metodologia_emae_ago_16.pdf", "tipo_de_indicador_descripcion anio mes periodo tipo_de_indicador valor observaciones"),
    ("estimador-mensual-de-actividad-economica-sectores", "emae_sectores", "mensual", "Estimador mensual de actividad económica. Sectores", (), ("anio", "mes", "codigo", "descripcion", "periodo", "tipo_de_indicador"), "https://www.indec.gob.ar/ftp/cuadros/economia/metodologia_emae_ago_16.pdf", "anio mes codigo descripcion periodo tipo_de_indicador valor observaciones"),
    ("pobreza_eph", "pobreza", "semestral", "Incidencia de la pobreza y la indigencia (EPH)", ("indigencia",), ("area_geografica_nom", "periodo"), "https://www.indec.gob.ar/ftp/cuadros/sociedad/metodologia_eph_continua.pdf", "area_geografica_nom area_geografica_cod periodo anio semestre tasa_pobreza_hogares tasa_pobreza_personas tasa_indigencia_hogares tasa_indigencia_personas observaciones"),
    ("mercado_trabajo_eph", "mercado_trabajo", "trimestral", "Principales tasas del mercado de trabajo (EPH)", ("desocupacion",), ("area_geografica_nom", "periodo"), "https://www.indec.gob.ar/ftp/cuadros/sociedad/metodologia_eph_continua.pdf", "area_geografica_nom area_geografica_cod periodo anio trimestre tasa_de_actividad tasa_de_empleo tasa_de_empleo_formal tasa_de_empleo_informal tasa_de_desocupacion tasa_de_ocupacion_demandante tasa_de_subocupacion tasa_de_subocupacion_demandante tasa_de_subocupacion_no_demandante observaciones"),
    ("canasta-crianza", "canasta_crianza", "mensual", "Valorización de la canasta de crianza", ("crianza",), ("Periodo",), "https://www.indec.gob.ar/indec/web/Nivel4-Tema-4-43-173", "anio Mes Periodo bys_men1 cuid_men1 tot_men1 bys_1a3 cuid_1a3 tot_1a3 bys_4a5 cuid_4a5 tot_4a5 bys_6a12 cuid_6a12 tot_6a12"),
    ("comercio_exterior_nomenclaturas", "comex_nomenclaturas", "referencia", "Códigos y denominaciones de comercio exterior", (), ("nombre_columna", "codigo"), "https://www.indec.gob.ar/ftp/cuadros/economia/metodologia_comex.pdf", "nombre_columna codigo codigo_descripcion"),
    ("comercio_exterior_exportacion_bienes", "exportaciones", "mensual", "Exportaciones de bienes por rubros y países de destino", ("comex_exportaciones",), ("Anio", "Mes", "Periodo", "rubro_cod", "subrubro_cod", "pais_cod"), "https://www.indec.gob.ar/ftp/cuadros/economia/metodologia_comex.pdf", "Anio Mes Periodo rubro_cod subrubro_cod pais_cod valor_FOB Peso_Neto"),
    ("comercio_exterior_importacion_bienes", "importaciones", "mensual", "Importaciones de bienes por uso económico y país de origen", ("comex_importaciones",), ("Anio", "Mes", "Periodo", "uso_economico_cod", "gce_cod", "pais_cod"), "https://www.indec.gob.ar/ftp/cuadros/economia/metodologia_comex.pdf", "Anio Mes Periodo uso_economico_cod gce_cod pais_cod valor_CIF peso_neto"),
)

ENDPOINTS: dict[str, EndpointInfo] = {}
_ALIAS_MAP: dict[str, str] = {}

for _raw, _short, _freq, _summary, _aliases, _keys, _url, _cols_str in _RAW_CATALOG:
    _py_name = _raw.replace("-", "_")
    _all_aliases = tuple(dict.fromkeys([_raw, _py_name, _short, *_aliases]))
    ENDPOINTS[_raw] = EndpointInfo(
        path=f"/{_raw}",
        name=_py_name,
        short_name=_short,
        frequency=_freq,
        aliases=_all_aliases,
        summary=_summary,
        pagination_key=_keys,
        columns=tuple(_cols_str.split()),
        methodology_url=_url,
    )
    for _a in (*_all_aliases, f"/{_raw}"):
        _ALIAS_MAP[_a.lower()] = _raw


def resolve_endpoint(endpoint: str) -> EndpointInfo | None:
    """Resuelve un nombre, ruta o alias al ``EndpointInfo`` oficial."""
    clean = endpoint.strip().lstrip("/").lower().removeprefix("v1/")
    key = _ALIAS_MAP.get(clean) or _ALIAS_MAP.get(clean.replace("_", "-"))
    return ENDPOINTS.get(key) if key else None


def list_endpoints() -> pd.DataFrame:
    """Devuelve un DataFrame con los 24 endpoints oficiales, frecuencia y método corto."""
    return pd.DataFrame(
        [
            {
                "metodo": f"client.get_{ep.short_name}",
                "endpoint": ep.path.lstrip("/"),
                "frecuencia": ep.frequency,
                "resumen": ep.summary,
                "columnas": ", ".join(ep.columns),
                "metodologia_url": ep.methodology_url,
            }
            for ep in ENDPOINTS.values()
        ]
    )
