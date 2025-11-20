import requests
from bs4 import BeautifulSoup
from concurrent.futures import ThreadPoolExecutor, as_completed
import pandas as pd
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
INPUT_EXCEL = PROJECT_ROOT / "inputs" / "Master_20251116.1.xlsx"
OUTPUT_EXCEL = PROJECT_ROOT / "outputs" / "Master_Completed.xlsx"

BASE = "https://policy.ideas-lab.ca"
URL = BASE + "/submission-index/"

headers = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120 Safari/537.36"
    )
}


def scrape_table():
    print("Descargando tabla principal...")

    r = requests.get(URL, headers=headers)
    soup = BeautifulSoup(r.text, "html.parser")

    rows = soup.select("table tbody tr")
    print("Filas encontradas:", len(rows))

    data = []

    for tr in rows:
        tds = tr.find_all("td")
        if len(tds) < 5:
            continue

        proposal_id = tds[0].get_text(strip=True)

        title_a = tds[1].find("a")
        if not title_a:
            continue

        title = title_a.get_text(strip=True)
        detail_url = title_a["href"]
        if detail_url.startswith("/"):
            detail_url = BASE + detail_url

        path = tds[2].get_text(strip=True)

        sponsor_a = tds[3].find("a")
        sponsoring_riding = sponsor_a.get_text(strip=True) if sponsor_a else ""

        cosponsor_count = tds[4].get_text(strip=True)

        data.append({
            "id": proposal_id,
            "title": title,
            "path": path,
            "sponsoring_riding": sponsoring_riding,
            "cosponsor_count": cosponsor_count,
            "detail_url": detail_url
        })

    return data


def scrape_detail(url):
    try:
        r = requests.get(url, headers=headers, timeout=10)
        soup = BeautifulSoup(r.text, "html.parser")

        cosponsors = []

        rows = soup.select("tr")

        for tr in rows:
            label_cell = tr.find("td", class_="policy_sub_label")
            value_cell = tr.find("td", class_="policy_sub_content")

            if not label_cell or not value_cell:
                continue

            label = label_cell.get_text(strip=True)

            if label == "Co-Sponsoring ridings:":
                raw = value_cell.get_text(strip=True)
                if raw:
                    cosponsors = [x.strip() for x in raw.split(",") if x.strip()]
                break

        return cosponsors

    except Exception as e:
        print(f"[ERROR] ({url}):", e)
        return []


def scrape_all_details(rows, max_workers=20):
    """Scrapea todas las páginas de detalle en paralelo."""
    print(f"Scrapeando detalles con {max_workers} hilos...")

    results = {}

    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = {
            executor.submit(scrape_detail, row["detail_url"]): row["id"]
            for row in rows
        }

        for future in as_completed(futures):
            pid = futures[future]
            try:
                results[pid] = future.result()
            except Exception as e:
                print(f"[ERROR FUTURE] {pid}:", e)
                results[pid] = []

    return results


def fill_excel(rows, detail_map):
    """Rellena el Excel con el número de propuestas patrocinadas y co-patrocinadas por Riding.

    - Sponsored: número de propuestas donde el Riding es el "Sponsoring EDA" (match por RidingID).
    - Co-Sponsor: número de propuestas donde el Riding aparece en "Co-Sponsoring ridings" (match por nombre).
    """

    print("Leyendo Excel...")
    df = pd.read_excel(INPUT_EXCEL)

    # Normalizar columnas base
    df["RidingID"] = df["RidingID"].astype(str).str.strip()
    df["Riding"] = df["Riding"].astype(str).str.strip()

    # Contadores globales
    sponsored_by_id: dict[str, int] = {}
    cosponsor_by_name: dict[str, int] = {}

    # 1) Contar propuestas patrocinadas por RidingID (desde índice)
    for row in rows:
        # Ejemplo de sponsoring_riding: "59003 - Burnaby North–Seymour"
        full = row.get("sponsoring_riding", "") or ""
        left, _sep, _right = full.partition("-")
        riding_id = left.strip()

        if riding_id:
            sponsored_by_id[riding_id] = sponsored_by_id.get(riding_id, 0) + 1

        # 2) Contar co-sponsors por nombre (desde detalle)
        cos_list = detail_map.get(row["id"], [])
        for cos in cos_list:
            name_norm = (cos or "").strip().lower()
            if not name_norm:
                continue
            cosponsor_by_name[name_norm] = cosponsor_by_name.get(name_norm, 0) + 1

    # 3) Rellenar el Excel con los totales
    df["Sponsored"] = 0
    df["Co-Sponsor"] = 0

    for i, excel_row in df.iterrows():
        excel_riding_id = str(excel_row["RidingID"]).strip()
        excel_riding_name_norm = str(excel_row["Riding"]).strip().lower()

        df.at[i, "Sponsored"] = sponsored_by_id.get(excel_riding_id, 0)
        df.at[i, "Co-Sponsor"] = cosponsor_by_name.get(excel_riding_name_norm, 0)

    print("Guardando Excel final...")
    df.to_excel(OUTPUT_EXCEL, index=False)
    print("✔ Excel generado:", OUTPUT_EXCEL)


if __name__ == "__main__":
    results = scrape_table()

    print("\nScrapeando detalles...")
    detail_map = scrape_all_details(results)

    print("\nRellenando Excel...")
    fill_excel(results, detail_map)
    print("\nListo!")
