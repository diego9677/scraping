# Guía de estilo y arquitectura para scrapers

Este proyecto está centrado 100% en **scraping**. Todo el código y la estructura giran alrededor de scrapers simples y claros.

## Estructura del proyecto

- `scrapers/`: aquí viven todos los scrapers en Python.
  - Patrón de nombre: `scrapers/{name}_scraper.py` o similar (por ejemplo `scraper_gis.py`).
- `inputs/`: archivos de entrada (por ejemplo Excels base entregados por el cliente).
- `outputs/`: **único lugar donde se guardan todos los resultados** (CSVs, Excels, etc.).
- `docs/`: documentación (este archivo) para entender rápidamente cómo se programa y se usa el scraping.

## Estilo de código para scrapers (Python)

- **Lenguaje**: Python.
- **Dependencias típicas**:
  - HTTP: `requests`.
  - HTML: `beautifulsoup4`, `lxml`.
  - Dinámico / JS: `playwright` (cuando haga falta).
  - DataFrames y exportación: `pandas`.

### Reglas de estilo

- **Funciones pequeñas**:
  - Dividir la lógica en funciones claras: `get_*`, `fetch_*`, `parse_*`, `export_*`, etc.
  - Mantener `main()` muy simple, solo orquesta.
- **snake_case** para funciones y variables.
- **Sin clases si no son necesarias**:
  - Preferir funciones y datos simples.
  - Usar clases solo si realmente ayuda a encapsular estado complejo.
- **Tipado ligero**:
  - Añadir tipos en parámetros y retornos cuando sea claro (por ejemplo `-> list[dict]`, `-> None`).
- **Comentarios mínimos pero útiles**:
  - Explicar solo partes no obvias (por ejemplo, trucos de paginación de una API, formatos raros, etc.).
- **Logs con `print`**:
  - Mostrar pasos importantes: qué se está descargando, cuántos registros, a qué archivo se exporta.

### Rutas y organización de archivos

Siempre usar rutas relativas a la raíz del proyecto para inputs y outputs, independientemente de desde dónde se ejecute el script.

Patrón recomendado dentro de los scrapers:

```python
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
inputs_dir = PROJECT_ROOT / "inputs"
outputs_dir = PROJECT_ROOT / "outputs"
```

- **Entradas**:
  - Leer desde `inputs_dir / "archivo_entrada.xlsx"` o similar.
- **Salidas**:
  - Escribir SIEMPRE en `outputs_dir`.
  - Ejemplos:
    - `outputs_dir / "txdot_commercial_signs.csv"`
    - `outputs_dir / "jersey_mikes_locations.xlsx"`

## Patrón general de un scraper

Estructura típica de un archivo `scraper_xxx.py`:

```python
from pathlib import Path
import requests
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
OUTPUTS_DIR = PROJECT_ROOT / "outputs"
OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)


def fetch_data(...):
    """Llama a la API o página y devuelve datos crudos."""
    ...


def parse_data(...):
    """Transforma los datos crudos a una lista de dicts limpia."""
    ...


def export_data(rows):
    """Convierte los datos a DataFrame y guarda el archivo en outputs/."""
    df = pd.DataFrame(rows)
    output_path = OUTPUTS_DIR / "nombre_archivo.csv"
    df.to_csv(output_path, index=False)
    print(f"Archivo generado: {output_path}")


def main() -> None:
    print("Iniciando scraper ...")
    raw = fetch_data(...)
    rows = parse_data(raw)
    export_data(rows)
    print("Listo.")


if __name__ == "__main__":
    main()
```

## Convenciones de outputs

- Todos los archivos generados se escriben en `outputs/`.
- Nombres descriptivos, en inglés y en lower_snake_case:
  - `txdot_commercial_signs.csv`
  - `txdot_certified_city_signs.csv`
  - `jersey_mikes_locations.xlsx`
  - `master_completed.xlsx`
- Columnas claras y estables:
  - Una fila por entidad (tienda, registro, propuesta, etc.).
  - Encabezados sin espacios raros, preferiblemente en inglés.

## Objetivo

El objetivo de esta guía es que cualquier persona (incluyendo una IA) pueda:

1. Entender rápidamente cómo están organizados los scrapers.
2. Crear un nuevo scraper siguiendo el mismo estilo.
3. Saber siempre dónde se escriben los resultados (`outputs/`).
