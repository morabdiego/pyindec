# PyINDEC

[![PyPI version](https://img.shields.io/pypi/v/pyindec.svg)](https://pypi.org/project/pyindec/)
[![Python versions](https://img.shields.io/pypi/pyversions/pyindec.svg)](https://pypi.org/project/pyindec/)
[![CI](https://github.com/morabdiego/pyindec/actions/workflows/ci.yml/badge.svg)](https://github.com/morabdiego/pyindec/actions/workflows/ci.yml)
[![Downloads](https://img.shields.io/pypi/dm/pyindec.svg)](https://pypi.org/project/pyindec/)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](https://github.com/morabdiego/pyindec/blob/main/LICENSE)

Cliente minimalista en Python para los **24 endpoints** de la [API de datos del INDEC](https://api.indec.gob.ar/docs). Resuelve autenticación JWT, reintentos, normalización de columnas y paginación automática (>1.000 filas), devolviendo directamente un `DataFrame` de `pandas`.

## Instalación

```bash
pip install pyindec
```

## Uso rápido

Generá tu token JWT gratuito en [api.indec.gob.ar](https://api.indec.gob.ar) y definilo en `INDEC_API_TOKEN` (o `TOKEN` / `API_KEY` en el entorno o en un archivo `.env`):

```python
from pyindec import IndecClient, list_endpoints

client = IndecClient()

# Inspeccionar los 24 métodos, frecuencias y endpoints sin llamadas a la red
list_endpoints()

# Consultar un mes completo de IPC paginando automáticamente (>1.000 filas)
df_ipc = client.get_ipc(anio=2025, mes=1, all_pages=True)

# Ventas en supermercados en 2025 (o autoservicios, centros_compras, electrodomesticos, etn_comercio)
df_super = client.get_supermercados(anio=2025, all_pages=True)
```

## Documentación

- **Métodos, paginación, códigos del INDEC y metodologías oficiales:** [docs/METODOS_Y_CODIGOS.md](https://github.com/morabdiego/pyindec/blob/main/docs/METODOS_Y_CODIGOS.md)
- **Referencia oficial de la API del INDEC:** [api.indec.gob.ar/docs](https://api.indec.gob.ar/docs)

## Autor y licencia

Creado y mantenido por **Diego Mora** ([@morabdiego](https://github.com/morabdiego)) · [morabdiego@gmail.com](mailto:morabdiego@gmail.com) · Licencia [MIT](https://github.com/morabdiego/pyindec/blob/main/LICENSE).
