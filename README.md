# PyINDEC

Desarrollado por [@morabdiego](https://github.com/morabdiego) · Contacto: [morabdiego@gmail.com](mailto:morabdiego@gmail.com)

Cliente minimalista en Python para consultar la [API de datos del INDEC](https://api.indec.gob.ar/docs) y recibir directamente un `DataFrame` de pandas.

La API del INDEC usa PostgREST (máximo 1.000 filas por request y paginación que exige ordenar por la clave compuesta de cada tabla). `pyindec` resuelve autenticación, reintentos, normalización de mayúsculas en columnas y paginación multi-página por detrás, para que el análisis y filtrado fino lo hagas directamente en `pandas`.

## Instalación

```bash
pip install pyindec
```

## Configuración del token

La API requiere un token JWT gratuito que se genera desde [api.indec.gob.ar](https://api.indec.gob.ar).

Podés pasarlo al instanciar el cliente o definir `INDEC_API_TOKEN` (también reconoce `INDEC_TOKEN`, `API_KEY` y `TOKEN`) en el entorno o en un archivo `.env` local:

```python
from pyindec import IndecClient

client = IndecClient()  # lee INDEC_API_TOKEN / TOKEN / API_KEY del entorno o .env
# o explícitamente:
# client = IndecClient(token="eyJhbG...")
```

## Uso básico y paginación (>1.000 filas)

Cada uno de los 21 endpoints tiene un método corto `client.get_<endpoint>(...)` (y también podés usar `client.get("endpoint", ...)` para rutas dinámicas).

- **Por defecto (`limit=1000`, `all_pages=False`)**: trae hasta 1.000 filas en 1 request (evita descargas accidentales en tablas enormes como `exportaciones` con >780.000 filas o `ipc` con >235.000 filas).
- **`all_pages=True`** (o `limit=None`): fuerza a paginar y traer **todas** las filas que cumplan el filtro, superando el límite de 1.000 por request.
- **`limit > 1000`**: pagina automáticamente en bloques de 1.000 hasta completar la cantidad pedida.
- **`select`**: opcionalmente pedí solo las columnas que necesitás (ej. `select=["periodo", "region", "valor"]`) para reducir payload y evitar columnas `*_null`.
- **`client.count(endpoint, **filters)`**: consulta la cantidad total de filas (`Prefer: count=exact`) antes de bajar una tabla grande.

```python
from pyindec import IndecClient, list_endpoints

client = IndecClient()

# Ver los 21 métodos, frecuencias (mensual/trimestral/semestral/anual) y columnas
list_endpoints()

# Consultar cuántas filas tiene una query antes de descargarla
client.count("ipc", anio=2025)  # -> ~24.576 filas

# Serie completa del EMAE (~1.638 filas mensuales -> pagina automáticamente en 2 requests)
df_emae = client.get_emae(all_pages=True)

# Un mes completo de IPC (~2.048 filas en 2025-01 -> all_pages=True + select para traer solo lo necesario)
df_ipc_ene = client.get_ipc(
    select=["periodo", "region", "descripcion", "valor"],
    anio=2025,
    mes=1,
    all_pages=True,
)

# Traer más de 1.000 filas sin bajar toda la tabla
df_ipc_muestra = client.get_ipc(anio=2025, limit=1500)

# Exportaciones mensuales de 2025-01 (~1.684 filas; normaliza 'anio'/'mes' -> 'Anio'/'Mes')
df_expo = client.get_exportaciones(anio=2025, mes=1, all_pages=True)

# Tablas chicas (<1.000 filas) salen completas en 1 request:
df_pobreza = client.get_pobreza()              # semestral (~20 filas)
df_trabajo = client.get_mercado_trabajo()      # trimestral (~41 filas)
df_crianza = client.get_canasta_crianza()      # mensual (~82 filas)

# El filtrado fino, ordenamiento y agregación se hacen en pandas:
df_alimentos = df_ipc_ene[df_ipc_ene["descripcion"].str.contains("alimentos", case=False, na=False)]
```

### Filtros soportados

Los filtros por `**kwargs` están pensados para acotar el volumen en el servidor antes de descargar (especialmente por `anio`, `mes` o `periodo` en las 15 series mensuales):

| Ejemplo | Envía a PostgREST | Uso |
|---|---|---|
| `anio=2025, mes=1` | `anio=eq.2025&mes=eq.1` | Igualdad (ideal para cortar series mensuales) |
| `region=["GBA", "Nacional"]` | `region=in.(GBA,Nacional)` | Lista de valores |
| `periodo="gte.202401"` | `periodo=gte.202401` | Cualquier operador PostgREST crudo (`gt.`, `gte.`, `lt.`, `lte.`, `neq.`, `ilike.`, `is.`) |

> **Notas sobre datos reales del INDEC:**
> - **Mayúsculas en columnas**: algunos endpoints usan `Anio`/`Mes`/`Periodo`/`Peso_Neto` y otros minúsculas. `pyindec` normaliza automáticamente los nombres tanto en filtros como en `select`.
> - **Columnas `*_null`**: la API devuelve columnas auxiliares como `valor_null` o `poblacion_null` que contienen el signo convencional del INDEC (`"..."`, `"///"`, `"s"`, etc.) cuando el valor numérico es nulo (`NaN`/`None`).
> - **Redondeo**: según aclara el INDEC, los totales obtenidos por suma y las variaciones calculadas a partir de la API pueden presentar diferencias menores respecto de los informes técnicos por redondeo de cifras parciales.

## Métodos cortos y endpoints oficiales

| Método | Frecuencia | Endpoint en `/v1` | Metodología oficial |
|---|---|---|---|
| `client.get_electrodomesticos()` | mensual | `/encuesta_electrodomesticos` | [Metodología Electrodomésticos](https://www.indec.gob.ar/ftp/cuadros/economia/metodologia_electro_2018.pdf) |
| `client.get_etn_comercio()` | mensual | `/etn_comercio` | [Metodología N° 44 (ETN)](https://www.indec.gob.ar/ftp/cuadros/economia/metodologia_etn_sam.pdf) |
| `client.get_ipc()` | mensual | `/ipc_nacional` | [Metodología N° 32](https://www.indec.gob.ar/ftp/cuadros/economia/metodologia_ipc_nacional_2019.pdf) |
| `client.get_canastas_cba_cbt()` | mensual | `/valorizacion_canastas_cba_cbt` | [Metodología N° 22](https://www.indec.gob.ar/ftp/cuadros/sociedad/EPH_metodologia_22_pobreza.pdf) |
| `client.get_emae()` | mensual | `/estimador-mensual-de-actividad-economica-nivel-general` | [Metodología N° 20](https://www.indec.gob.ar/ftp/cuadros/economia/metodologia_emae_ago_16.pdf) |
| `client.get_emae_sectores()` | mensual | `/estimador-mensual-de-actividad-economica-sectores` | [Metodología N° 20](https://www.indec.gob.ar/ftp/cuadros/economia/metodologia_emae_ago_16.pdf) |
| `client.get_pobreza()` | semestral | `/pobreza_eph` | [Metodología EPH](https://www.indec.gob.ar/ftp/cuadros/sociedad/metodologia_eph_continua.pdf) |
| `client.get_mercado_trabajo()` | trimestral | `/mercado_trabajo_eph` | [Metodología EPH](https://www.indec.gob.ar/ftp/cuadros/sociedad/metodologia_eph_continua.pdf) |
| `client.get_canasta_crianza()` | mensual | `/canasta-crianza` | [Canasta de crianza](https://www.indec.gob.ar/indec/web/Nivel4-Tema-4-43-173) |
| `client.get_salarios()` | mensual | `/indice_salarios` | [Metodología N° 16](https://www.indec.gob.ar/ftp/cuadros/sociedad/cvs_metodologia.pdf) |
| `client.get_icc()` | mensual | `/icc_precios_construccion` | [Metodología N° 9](https://www.indec.gob.ar/ftp/cuadros/economia/metodologia_icc.pdf) |
| `client.get_sipm()` | mensual | `/sipm_precios_mayoristas` | [Metodología N° 8](https://www.indec.gob.ar/ftp/cuadros/economia/metodologia1_8_sipm.pdf) |
| `client.get_obras_publicas()` | mensual | `/redeterminacion_precios_contratos_obras_publicas` | [Obra Pública](https://www.indec.gob.ar/indec/web/Nivel4-Tema-3-5-112) |
| `client.get_ipi_manufacturero()` | mensual | `/ipi_manufacturero` | [Metodología N° 31](https://www.indec.gob.ar/ftp/cuadros/economia/metodologia_ipi_manufacturero_2019.pdf) |
| `client.get_ipi_minero()` | mensual | `/ipi_minero` | [Metodología N° 41](https://www.indec.gob.ar/ftp/cuadros/economia/metodologia_ipi_minero.pdf) |
| `client.get_exportaciones()` | mensual | `/comercio_exterior_exportacion_bienes` | [Metodología N° 26](https://www.indec.gob.ar/ftp/cuadros/economia/metodologia_comex.pdf) |
| `client.get_importaciones()` | mensual | `/comercio_exterior_importacion_bienes` | [Metodología N° 26](https://www.indec.gob.ar/ftp/cuadros/economia/metodologia_comex.pdf) |
| `client.get_comex_nomenclaturas()` | referencia | `/comercio_exterior_nomenclaturas` | [Metodología N° 26](https://www.indec.gob.ar/ftp/cuadros/economia/metodologia_comex.pdf) |
| `client.get_poblacion_nacional()` | anual | `/proyecciones_poblacion_nacional_2022_2040` | [Proyecciones Nacionales](https://www.indec.gob.ar/ftp/cuadros/publicaciones/proyecciones_nacionales_2022_2040.pdf) |
| `client.get_poblacion_jurisdiccion()` | anual | `/proyecciones_poblacion_jurisdiccion_2022_2040` | [Proyecciones Jurisdicciones](https://www.indec.gob.ar/ftp/cuadros/publicaciones/proyecciones_jurisdicciones_2022_2040.pdf) |
| `client.get_poblacion_departamento()` | anual | `/estimaciones_poblacion_departamento_2022_2035` | [Estimaciones Departamentos](https://www.indec.gob.ar/ftp/cuadros/publicaciones/estimaciones_departamentos_2022_2035.pdf) |

Para el detalle de columnas, clasificadores, volúmenes reales y códigos internos del INDEC, ver [docs/METODOS_Y_CODIGOS.md](docs/METODOS_Y_CODIGOS.md).

## Manejo de errores

- `IndecAuthError`: token faltante o HTTP 401.
- `IndecAPIError`: cualquier otro error HTTP / PostgREST (expone `status_code`, `code`, `message`, `details`, `hint`).
- Ambas heredan de `IndecError`.

## Autor y licencia

Creado y mantenido por **Diego Mora** ([@morabdiego](https://github.com/morabdiego)). Licencia MIT.
