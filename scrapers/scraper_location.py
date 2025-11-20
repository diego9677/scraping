import os
from typing import Any, Dict, List, Tuple

import pandas as pd
import requests
from bs4 import BeautifulSoup
from pathlib import Path


BASE_WEBSITE_URL = "https://www.jerseymikes.com"
BASE_API_URL = "https://bapi.prd.jerseymikes.com/api/v0"


def get_states() -> List[Tuple[str, str]]:
    """Obtiene la lista de estados desde /locations/usa.

    Returns:
        Lista de tuplas (subdivision_code, subdivision_name).
    """
    url = f"{BASE_WEBSITE_URL}/locations/usa"
    resp = requests.get(url, timeout=30)
    resp.raise_for_status()

    soup = BeautifulSoup(resp.text, "html.parser")

    states: List[Tuple[str, str]] = []

    for a_tag in soup.find_all("a", href=True):
        href: str = a_tag["href"]
        if "/locations/US-" in href:
            if href.startswith("/"):
                full_url = f"{BASE_WEBSITE_URL}{href}"
            else:
                full_url = href

            # Texto viene como "California (406)", nos quedamos solo con el nombre
            text = a_tag.get_text(strip=True)
            if "(" in text:
                name = text.split("(")[0].strip()
            else:
                name = text

            # Extraer subdivision code del path: /locations/US-CA
            subdivision_code = full_url.rstrip("/").split("/")[-1]

            states.append((subdivision_code, name))

    # Deduplicar por subdivision_code
    unique: Dict[str, str] = {}
    for code, name in states:
        unique[code] = name

    return [(code, unique[code]) for code in sorted(unique.keys())]


def fetch_state_locations(subdivision_code: str, subdivision_name: str) -> List[Dict[str, Any]]:
    """Obtiene todas las tiendas abiertas para un estado usando la API bySubdivision.

    Args:
        subdivision_code: Código de subdivisión, por ejemplo "US-CA".
        subdivision_name: Nombre del estado, por ejemplo "California".

    Returns:
        Lista de diccionarios normalizados con datos de tienda abierta.
    """
    page_size = 50
    page_number = 0

    all_locations: List[Dict[str, Any]] = []

    # Primera llamada para conocer totalPages
    url = f"{BASE_API_URL}/stores/bySubdivision"
    params = {
        "subdivisionCode": subdivision_code,
        "pageSize": page_size,
        "pageNumber": page_number,
    }

    resp = requests.get(url, params=params, timeout=30)
    resp.raise_for_status()

    payload = resp.json()
    data = payload.get("data", {})
    total_pages = int(data.get("totalPages", 1))

    all_locations.extend(_parse_open_locations_page(data, subdivision_code, subdivision_name))

    # Resto de páginas
    for page_number in range(1, total_pages):
        params["pageNumber"] = page_number
        resp = requests.get(url, params=params, timeout=30)
        resp.raise_for_status()
        payload = resp.json()
        data = payload.get("data", {})
        all_locations.extend(_parse_open_locations_page(data, subdivision_code, subdivision_name))

    return all_locations


def fetch_state_coming_soon(subdivision_code: str, subdivision_name: str) -> List[Dict[str, Any]]:
    """Obtiene todas las tiendas coming soon para un estado usando la API comingSoon.

    Args:
        subdivision_code: Código de subdivisión, por ejemplo "US-MN".
        subdivision_name: Nombre del estado.

    Returns:
        Lista de diccionarios normalizados con datos de tienda coming soon.
    """
    url = f"{BASE_API_URL}/stores/comingSoon"
    params = {
        "subdivisionCode": subdivision_code,
    }

    resp = requests.get(url, params=params, timeout=30)
    resp.raise_for_status()

    payload = resp.json()
    data = payload.get("data", {})

    return _parse_coming_soon_page(data, subdivision_code, subdivision_name)


def _parse_open_locations_page(
    data: Dict[str, Any], subdivision_code: str, subdivision_name: str
) -> List[Dict[str, Any]]:
    """Parsea un payload de la API bySubdivision para tiendas abiertas."""
    results: List[Dict[str, Any]] = []

    open_stores = data.get("openStores", []) or []

    for store in open_stores:
        results.append(_normalize_store(store, subdivision_code, subdivision_name, False))

    return results


def _parse_coming_soon_page(
    data: Dict[str, Any], subdivision_code: str, subdivision_name: str
) -> List[Dict[str, Any]]:
    """Parsea un payload de la API comingSoon para tiendas futuras."""
    results: List[Dict[str, Any]] = []

    coming_soon_stores = data.get("comingSoonStores", []) or []

    for store in coming_soon_stores:
        results.append(_normalize_store(store, subdivision_code, subdivision_name, True))

    return results


def _normalize_store(
    store: Dict[str, Any],
    subdivision_code: str,
    subdivision_name: str,
    coming_soon: bool,
) -> Dict[str, Any]:
    """Normaliza un registro de tienda a un diccionario plano.

    Args:
        store: Registro bruto de la API.
        subdivision_code: Código de subdivisión (US-CA).
        subdivision_name: Nombre del estado.
        coming_soon: Indica si la tienda es coming soon.

    Returns:
        Diccionario con las columnas normalizadas.
    """
    address = store.get("address", {}) or {}

    standard_hours = store.get("standardHours") or {}
    open_date = store.get("openDate") or ""

    return {
        "store_id": store.get("id"),
        "store_number": store.get("number"),
        "name": store.get("name") or "",
        "street1": address.get("street1") or "",
        "street2": address.get("street2") or "",
        "city": address.get("city") or "",
        "subdivision_code": address.get("subdivisionCode") or subdivision_code,
        "subdivision_name": address.get("subdivisionName") or subdivision_name,
        "postal_code": address.get("postalCode") or "",
        "address_title": address.get("title") or "",
        "time_zone": store.get("timeZone") or "",
        "coming_soon": coming_soon,
        "status": "COMING_SOON" if coming_soon else "OPEN",
        "open_date": open_date,
        # Dejamos horas como JSON para no complicar el Excel; el cliente puede formatearlo luego.
        "standard_hours": standard_hours,
    }


def export_to_excel(locations: List[Dict[str, Any]], output_path: str) -> None:
    """Exporta la lista de tiendas a un archivo Excel con dos hojas.

    - Hoja "open_locations": tiendas abiertas.
    - Hoja "coming_soon": tiendas coming soon.
    """
    if not locations:
        raise ValueError("No hay locations para exportar.")

    df = pd.DataFrame(locations)

    open_df = df[df["coming_soon"] == False].copy()  # noqa: E712
    coming_soon_df = df[df["coming_soon"] == True].copy()  # noqa: E712

    os.makedirs(os.path.dirname(output_path), exist_ok=True)

    with pd.ExcelWriter(output_path, engine="openpyxl") as writer:
        open_df.to_excel(writer, sheet_name="Open Stores", index=False)
        coming_soon_df.to_excel(writer, sheet_name="Coming Soon", index=False)


def main() -> None:
    """Ejecuta el flujo completo de scraping y exportación.

    1. Obtiene estados desde /locations/usa.
    2. Para cada estado, consulta la API bySubdivision paginada.
    3. Normaliza los datos y genera un Excel con dos hojas.
    """
    print("Obteniendo lista de estados...")
    states = get_states()
    print(f"Estados encontrados: {len(states)}")

    all_locations: List[Dict[str, Any]] = []

    for subdivision_code, subdivision_name in states:
        print(f"Procesando estado {subdivision_name} ({subdivision_code})...")
        try:
            state_open_locations = fetch_state_locations(subdivision_code, subdivision_name)
            print(f"  Tiendas abiertas: {len(state_open_locations)}")
            all_locations.extend(state_open_locations)

            state_coming_soon_locations = fetch_state_coming_soon(
                subdivision_code, subdivision_name
            )
            print(f"  Coming soon: {len(state_coming_soon_locations)}")
            all_locations.extend(state_coming_soon_locations)
        except Exception as exc:  # noqa: BLE001
            print(f"  Error al procesar {subdivision_code}: {exc}")

    print(f"Total de tiendas recopiladas: {len(all_locations)}")

    project_root = Path(__file__).resolve().parent.parent
    output_path = str(project_root / "outputs" / "jersey_mikes_locations.xlsx")
    print(f"Exportando a Excel: {output_path}...")
    export_to_excel(all_locations, output_path)

    open_count = sum(1 for loc in all_locations if not loc.get("coming_soon"))
    coming_soon_count = sum(1 for loc in all_locations if loc.get("coming_soon"))

    print("Resumen:")
    print(f"  Abiertas: {open_count}")
    print(f"  Coming soon: {coming_soon_count}")
    print("Listo.")


if __name__ == "__main__":
    main()
