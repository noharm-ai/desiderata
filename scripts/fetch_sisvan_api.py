#!/usr/bin/env python3
"""Fetch SISVAN state nutritional data from the Brazilian Open Data API.

The API endpoint is documented at:
https://apidadosabertos.saude.gov.br/v1/#/SISVAN/get_sisvan_estado_nutricional

This script queries the endpoint for a given Brazilian state (UF) and year,
returns the JSON payload and optionally stores it under the ``data/`` folder of the
project.

Usage examples::
    python fetch_sisvan_api.py --state SP --year 2025 --output data/sisvan_2025_SP.json
    python fetch_sisvan_api.py --state ALL --year 2025 --output data/sisvan_2025.json

The ``--state`` argument can be a two‑letter UF code (e.g., ``SP``) or the value
``ALL`` to retrieve data for every state.  The API does not require authentication
but respects the standard rate limiting policies of the service.
"""
import argparse
import json
import os
import sys
from pathlib import Path

import requests

API_BASE = "https://apidadosabertos.saude.gov.br/v1/sisvan/estado_nutricional"

def fetch_state_data(state: str, year: int):
    """Fetch SISVAN data for a specific state and year.

    Parameters
    ----------
    state: str
        Two‑letter UF code (e.g., "SP") or "ALL" to fetch every state.
    year: int
        Year of interest (e.g., 2025).
    """
    params = {
        "uf": state,
        "ano": year,
    }
    try:
        response = requests.get(API_BASE, params=params, timeout=30)
        response.raise_for_status()
    except requests.RequestException as exc:
        sys.stderr.write(f"Error contacting SISVAN API: {exc}\n")
        sys.exit(1)
    return response.json()

def main():
    parser = argparse.ArgumentParser(description="Download SISVAN 2025 data via the public API.")
    parser.add_argument("--state", default="ALL", help="UF code (e.g., SP) or ALL for every state.")
    parser.add_argument("--year", type=int, default=2025, help="Year to fetch (default: 2025).")
    parser.add_argument("--output", default="data/sisvan_2025.json", help="File path to store the JSON result.")
    args = parser.parse_args()

    data = fetch_state_data(args.state, args.year)

    # Ensure output directory exists
    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    with out_path.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    print(f"SISVAN data saved to {out_path}")

if __name__ == "__main__":
    main()
