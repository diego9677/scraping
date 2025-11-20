import requests
import pandas as pd
import math
from pathlib import Path


def download_arcgis_layer(feature_url: str, output_csv: str, max_batches: int | None = None) -> None:
    """Descarga una capa de ArcGIS FeatureServer en CSV manejando paginación.

    Este helper usa la API de `query` del FeatureServer para:
    - Consultar el `maxRecordCount` soportado por el servicio.
    - Contar el total de registros de la capa.
    - Iterar en lotes hasta traer todos los registros o hasta `max_batches` (modo demo).

    Args:
        feature_url: URL base del layer en el FeatureServer, por ejemplo::

            https://services.arcgis.com/<ORG_ID>/arcgis/rest/services/<NOMBRE>/FeatureServer/0

        output_csv: Ruta del archivo CSV de salida.
        max_batches: Número máximo de lotes a descargar. Si es ``None``,
            descarga todos los registros. Útil para una demo rápida (por
            ejemplo, ``max_batches=2`` descarga solo las primeras páginas).
    """

    print("==============================")
    print(f"Descargando capa desde: {feature_url}")

    # 1) Obtener metadata de la capa para conocer maxRecordCount
    info_response = requests.get(f"{feature_url}?f=json")
    info_response.raise_for_status()
    info = info_response.json()

    max_record_count = info.get("maxRecordCount", 2000)
    print(f"Max records por request reportado por el servicio: {max_record_count}")

    # 2) Contar el total de registros existentes
    count_params = {
        "where": "1=1",
        "returnCountOnly": "true",
        "f": "json",
    }

    count_response = requests.get(f"{feature_url}/query", params=count_params)
    count_response.raise_for_status()
    count_res = count_response.json()
    total_records = count_res.get("count", 0)

    print(f"Total de registros reportados por el servicio: {total_records}")

    if total_records == 0:
        print("No se encontraron registros para esta capa. No se generará CSV.")
        return

    # 3) Calcular número total de lotes necesarios
    total_batches = math.ceil(total_records / max_record_count)

    # Si estamos en modo demo, limitamos la cantidad de lotes
    if max_batches is not None:
        num_batches = min(total_batches, max_batches)
        print(
            f"Modo demo activado: descargando solo {num_batches} "
            f"de {total_batches} lotes totales."
        )
    else:
        num_batches = total_batches
        print(f"Descargando en {num_batches} lotes para cubrir todos los registros...")

    all_rows: list[dict] = []

    # 4) Loop de paginación usando resultOffset + resultRecordCount
    for batch_index in range(num_batches):
        offset = batch_index * max_record_count
        print(
            "   > Descargando lote "
            f"{batch_index + 1}/{num_batches} (offset={offset})"
        )

        params = {
            "where": "1=1",  # traer todos los registros
            "outFields": "*",  # traer todos los campos
            "f": "json",
            "resultOffset": offset,
            "resultRecordCount": max_record_count,
        }

        batch_response = requests.get(f"{feature_url}/query", params=params)
        batch_response.raise_for_status()
        res = batch_response.json()

        features = res.get("features", [])
        if not features:
            print("      - Lote vacío (sin features). Se detiene la descarga anticipadamente.")
            break

        rows = [feature["attributes"] for feature in features]
        all_rows.extend(rows)

    if not all_rows:
        print("No se descargaron filas. Revisa la URL del FeatureServer o los filtros.")
        return

    # 5) Convertir a DataFrame y guardar CSV
    df = pd.DataFrame(all_rows)
    df.to_csv(output_csv, index=False, encoding="utf-8")

    print(f"\nArchivo CSV generado correctamente: {output_csv}\n")


def main() -> None:
    """Punto de entrada simple para descargar las capas de TxDOT.

    Este main está pensado para mostrar una demo rápida al cliente:

    - Puedes activar `DEMO_MODE = True` para traer solo unas pocas páginas
      de cada capa (ideal para la llamada / pantalla compartida).
    - Para descargar el dataset completo, cambia `DEMO_MODE = False`.

    NOTA: Debes reemplazar las URLs de ejemplo por las URLs reales de
    cada layer, que se obtienen en ArcGIS en:
    "Layers" -> (TxDOT Commercial Signs / TxDOT Certified City Signs)
    -> menú "•••" -> "Show Table" -> pestaña API / URL del FeatureServer.
    """

    # ------------------------------------------------------------------
    # Configuración principal
    # ------------------------------------------------------------------
    DEMO_MODE = True  # ponlo en False para descargar todo el dataset
    DEMO_MAX_BATCHES = 2  # cuántos lotes bajar en modo demo

    # URLs de ejemplo. Sustituir por las URLs reales de cada layer.
    commercial_signs_url = (
        "https://services.arcgis.com/KTcxiTD9dsQw4r7Z/arcgis/rest/services/Commercial_Signs_Test/FeatureServer/0"
    )

    certified_city_signs_url = (
        "https://services.arcgis.com/KTcxiTD9dsQw4r7Z/arcgis/rest/services/TxDOT_Certified_City_Signs/FeatureServer/0"
    )

    # Directorio de salida para los archivos CSV (carpeta outputs en la raíz).
    project_root = Path(__file__).resolve().parent.parent
    output_dir = project_root / "outputs"
    output_dir.mkdir(parents=True, exist_ok=True)

    # Nombres de archivos de salida dentro de la carpeta outputs.
    commercial_signs_output = str(output_dir / "txdot_commercial_signs.csv")
    certified_city_signs_output = str(output_dir / "txdot_certified_city_signs.csv")

    if DEMO_MODE:
        print("\n*** MODO DEMO ACTIVADO ***")
        print(
            "Solo se descargarán las primeras páginas de cada capa "
            f"(max_batches={DEMO_MAX_BATCHES}).\n"
        )
        max_batches = DEMO_MAX_BATCHES
    else:
        print("\n*** DESCARGA COMPLETA ***")
        print("Se intentarán descargar todos los registros disponibles.\n")
        max_batches = None

    # Descarga de la capa: TxDOT Commercial Signs
    download_arcgis_layer(
        feature_url=commercial_signs_url,
        output_csv=commercial_signs_output,
        max_batches=max_batches,
    )

    # Descarga de la capa: TxDOT Certified City Signs
    download_arcgis_layer(
        feature_url=certified_city_signs_url,
        output_csv=certified_city_signs_output,
        max_batches=max_batches,
    )


if __name__ == "__main__":
    main()
