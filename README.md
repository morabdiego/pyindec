# PyINDEC

Desarrollado por [@morabdiego](https://github.com/morabdiego) · Contacto: [morabdiego@gmail.com](mailto:morabdiego@gmail.com)

Cliente minimalista en Python para consultar la [API de datos del INDEC](https://api.indec.gob.ar/docs) y recibir directamente un `DataFrame` de pandas.

La API del INDEC usa PostgREST (máximo 1.000 filas por request y paginación que exige ordenar por la clave compuesta de cada tabla). `pyindec` resuelve autenticación, reintentos, normalización de mayúsculas en columnas y paginación automática por detrás, para que el resto del análisis y filtrado lo hagas directamente en `pandas`.

## Instalación

```bash
pip install pyindec
```

## Configuración del token

La API requiere un token JWT gratuito que se genera desde [api.indec.gob.ar](https://api.indec.gob.ar).

Podés pasarlo al instanciar el cliente o definir `INDEC_API_TOKEN` (o `API_KEY`) en el entorno o en un archivo `.env` local:

```python
from pyindec import IndecClient

client = IndecClient()  # lee INDEC_API_TOKEN / API_KEY del entorno o .env
# o explícitamente:
# client = IndecClient(token="eyJhbG...")
```

## Uso básico

Usá los métodos cortos bajo `client.get.<endpoint>(...)` — o `client.get("endpoint", ...)` para cualquier ruta dinámica. Por defecto pagina automáticamente todos los registros que cumplan el filtro; si pasás `limit` (1..1000), trae solo esa página.

```python
from pyindec import IndecClient, list_endpoints

client = IndecClient()

# Ver los 19 métodos cortos, endpoints oficiales y columnas
list_endpoints()

# Serie completa del EMAE (paginada automáticamente)
df_emae = client.get.emae()

# IPC nacional desde 2024 para GBA y Nacional (filtros para acotar volumen)
df_ipc = client.get.ipc(anio="gte.2024", region=["GBA", "Nacional"])

# Muestra rápida de 50 filas de exportaciones 2024
df_expo = client.get.exportaciones(anio=2024, limit=50)

# También podés llamar a client.get(...) con cualquier nombre o ruta de /v1
df_otro = client.get("ipc_nacional", anio=2024, limit=10)

# El filtrado fino, ordenamiento y agregación se hacen en pandas:
df_alimentos = df_ipc[df_ipc["descripcion"].str.contains("alimentos", case=False, na=False)]
```

### Filtros soportados en `client.get`

Los filtros por `**kwargs` están pensados para acotar el volumen en el servidor antes de descargar:

| Ejemplo | Envía a PostgREST | Uso |
|---|---|---|
| `anio=2024` | `anio=eq.2024` | Igualdad |
| `region=["GBA", "Nacional"]` | `region=in.(GBA,Nacional)` | Lista de valores |
| `anio="gte.2024"` | `anio=gte.2024` | Cualquier operador PostgREST crudo (`gt.`, `gte.`, `lt.`, `lte.`, `neq.`, `ilike.`, `is.`) |

> Nota: algunos endpoints usan mayúsculas en sus columnas (`Anio`, `Periodo`, `Peso_Neto`) y otros minúsculas. `pyindec` normaliza automáticamente el nombre de los filtros según la tabla consultada.

## Métodos cortos y endpoints oficiales

| Método | Endpoint en `/v1` | Metodología oficial |
|---|---|---|
| `client.get.ipc()` | `/ipc_nacional` | [Metodología N° 32](https://www.indec.gob.ar/ftp/cuadros/economia/metodologia_ipc_nacional_2019.pdf) |
| `client.get.canastas_cba_cbt()` | `/valorizacion_canastas_cba_cbt` | [Metodología N° 22](https://www.indec.gob.ar/ftp/cuadros/sociedad/EPH_metodologia_22_pobreza.pdf) |
| `client.get.emae()` | `/estimador-mensual-de-actividad-economica-nivel-general` | [Metodología N° 20](https://www.indec.gob.ar/ftp/cuadros/economia/metodologia_emae_ago_16.pdf) |
| `client.get.emae_sectores()` | `/estimador-mensual-de-actividad-economica-sectores` | [Metodología N° 20](https://www.indec.gob.ar/ftp/cuadros/economia/metodologia_emae_ago_16.pdf) |
| `client.get.pobreza()` | `/pobreza_eph` | [Metodología EPH](https://www.indec.gob.ar/ftp/cuadros/sociedad/metodologia_eph_continua.pdf) |
| `client.get.mercado_trabajo()` | `/mercado_trabajo_eph` | [Metodología EPH](https://www.indec.gob.ar/ftp/cuadros/sociedad/metodologia_eph_continua.pdf) |
| `client.get.canasta_crianza()` | `/canasta-crianza` | [Canasta de crianza](https://www.indec.gob.ar/indec/web/Nivel4-Tema-4-43-173) |
| `client.get.salarios()` | `/indice_salarios` | [Metodología N° 16](https://www.indec.gob.ar/ftp/cuadros/sociedad/cvs_metodologia.pdf) |
| `client.get.icc()` | `/icc_precios_construccion` | [Metodología N° 9](https://www.indec.gob.ar/ftp/cuadros/economia/metodologia_icc.pdf) |
| `client.get.sipm()` | `/sipm_precios_mayoristas` | [Metodología N° 8](https://www.indec.gob.ar/ftp/cuadros/economia/metodologia1_8_sipm.pdf) |
| `client.get.obras_publicas()` | `/redeterminacion_precios_contratos_obras_publicas` | [Obra Pública](https://www.indec.gob.ar/indec/web/Nivel4-Tema-3-5-112) |
| `client.get.ipi_manufacturero()` | `/ipi_manufacturero` | [Metodología N° 31](https://www.indec.gob.ar/ftp/cuadros/economia/metodologia_ipi_manufacturero_2019.pdf) |
| `client.get.ipi_minero()` | `/ipi_minero` | [Metodología N° 41](https://www.indec.gob.ar/ftp/cuadros/economia/metodologia_ipi_minero.pdf) |
| `client.get.exportaciones()` | `/comercio_exterior_exportacion_bienes` | [Metodología N° 26](https://www.indec.gob.ar/ftp/cuadros/economia/metodologia_comex.pdf) |
| `client.get.importaciones()` | `/comercio_exterior_importacion_bienes` | [Metodología N° 26](https://www.indec.gob.ar/ftp/cuadros/economia/metodologia_comex.pdf) |
| `client.get.comex_nomenclaturas()` | `/comercio_exterior_nomenclaturas` | [Metodología N° 26](https://www.indec.gob.ar/ftp/cuadros/economia/metodologia_comex.pdf) |
| `client.get.poblacion_nacional()` | `/proyecciones_poblacion_nacional_2022_2040` | [Proyecciones Nacionales](https://www.indec.gob.ar/ftp/cuadros/publicaciones/proyecciones_nacionales_2022_2040.pdf) |
| `client.get.poblacion_jurisdiccion()` | `/proyecciones_poblacion_jurisdiccion_2022_2040` | [Proyecciones Jurisdicciones](https://www.indec.gob.ar/ftp/cuadros/publicaciones/proyecciones_jurisdicciones_2022_2040.pdf) |
| `client.get.poblacion_departamento()` | `/estimaciones_poblacion_departamento_2022_2035` | [Estimaciones Departamentos](https://www.indec.gob.ar/ftp/cuadros/publicaciones/estimaciones_departamentos_2022_2035.pdf) |

Para el detalle de columnas, clasificadores y códigos internos del INDEC, ver [docs/METODOS_Y_CODIGOS.md](docs/METODOS_Y_CODIGOS.md).

## Manejo de errores

- `IndecAuthError`: token faltante o HTTP 401.
- `IndecAPIError`: cualquier otro error HTTP / PostgREST (expone `status_code`, `code`, `message`, `details`, `hint`).
- Ambas heredan de `IndecError`.

## Autor y licencia

Creado y mantenido por **Diego Mora** ([@morabdiego](https://github.com/morabdiego)). Licencia MIT.
