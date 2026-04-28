#!/usr/bin/env python3
"""Download SISVAN 2025 dataset from Base dos Dados and save as JSON.
Requires the `basedosdados` Python package and a Google Cloud project with BigQuery billing enabled.
"""
import basedosdados as bd
import json
import os

# Update these variables with your Google Cloud project ID
def get_billing_project_id():
    return os.getenv("BILLING_PROJECT_ID")  # Or replace with your project ID string

# Dataset and table identifiers from Base dos Dados
DATASET_ID = "d0b61e1c-2ff2-43e7-b32f-5a054ba9b688"
TABLE_ID = "6e763e07-9b83-487e-9135-fca7872b1f16"

def download_sisvan_2025(output_path="data/sisvan_2025.json"):
    billing_project = get_billing_project_id()
    if not billing_project:
        raise RuntimeError("BILLING_PROJECT_ID environment variable not set.")
    # Configure global billing project for basedosdados
    bd.config.billing_project_id = billing_project
    # Build SQL query for year 2025
    query = f"SELECT * FROM `basedosdados.br_sisvan.estado_nutricional` WHERE ano = 2025"
    # Download result as DataFrame and convert to list of dicts
    df = bd.download(query=query, savepath="/tmp/sisvan_2025.parquet")
    # Convert to JSON structure (list of records)
    records = df.to_dict(orient="records")
    # Ensure output directory exists
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(records, f, ensure_ascii=False, indent=2)
    print(f"SISVAN 2025 data saved to {output_path}")

if __name__ == "__main__":
    download_sisvan_2025()
