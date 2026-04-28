#!/usr/bin/env python3
"""Fetch SISVAN nutritional status data from SISAPS/Ministério da Saúde.

Source: https://sisaps.saude.gov.br/sisvan/relatoriopublico/estadonutricional
Returns pre-aggregated HTML tables with IMC x Idade by region and state.

Usage:
    python scripts/fetch_panorama.py
    python scripts/fetch_panorama.py --year 2025 --output data/sisvan_2025.json
"""
import re
import json
import argparse
import time
from datetime import date
from pathlib import Path

import requests

REPORT_URL = "https://sisaps.saude.gov.br/sisvan/relatoriopublico/estadonutricional"

# The SISVAN report portal only returns sex-disaggregated data for "todos".
# Masculino/feminino filters return zero values in the nutritional status report.
SEX_OPTIONS = {
    "todos": "1",
}

REGION_MAP = {
    "NORTE": "N",
    "NORDESTE": "NE",
    "SUDESTE": "SDE",
    "SUL": "S",
    "CENTRO-OESTE": "CO",
}

REGION_LABELS = {
    "N": "Norte",
    "NE": "Nordeste",
    "SDE": "Sudeste",
    "S": "Sul",
    "CO": "Centro-Oeste",
}

UF_NAMES = {
    "AC": "Acre", "AL": "Alagoas", "AP": "Amapá", "AM": "Amazonas",
    "BA": "Bahia", "CE": "Ceará", "DF": "Distrito Federal", "ES": "Espírito Santo",
    "GO": "Goiás", "MA": "Maranhão", "MT": "Mato Grosso", "MS": "Mato Grosso do Sul",
    "MG": "Minas Gerais", "PA": "Pará", "PB": "Paraíba", "PR": "Paraná",
    "PE": "Pernambuco", "PI": "Piauí", "RJ": "Rio de Janeiro", "RN": "Rio Grande do Norte",
    "RS": "Rio Grande do Sul", "RO": "Rondônia", "RR": "Roraima", "SC": "Santa Catarina",
    "SP": "São Paulo", "SE": "Sergipe", "TO": "Tocantins",
}

UF_REGIONS = {
    "AC": "N", "AP": "N", "AM": "N", "PA": "N", "RO": "N", "RR": "N", "TO": "N",
    "AL": "NE", "BA": "NE", "CE": "NE", "MA": "NE", "PB": "NE", "PE": "NE",
    "PI": "NE", "RN": "NE", "SE": "NE",
    "ES": "SDE", "MG": "SDE", "RJ": "SDE", "SP": "SDE",
    "PR": "S", "RS": "S", "SC": "S",
    "DF": "CO", "GO": "CO", "MT": "CO", "MS": "CO",
}


def clean_number(s):
    s = s.strip().replace(".", "").replace(",", ".")
    try:
        return int(float(s))
    except (ValueError, TypeError):
        return 0


def clean_pct(s):
    s = s.strip().replace("%", "").replace(",", ".")
    try:
        return round(float(s), 2)
    except (ValueError, TypeError):
        return 0.0


def unescape(s):
    entities = {
        "&atilde;": "ã", "&otilde;": "õ", "&oacute;": "ó", "&eacute;": "é",
        "&uacute;": "ú", "&iacute;": "í", "&ccedil;": "ç", "&aacute;": "á",
        "&ecirc;": "ê", "&ocirc;": "ô", "&Atilde;": "Ã", "&nbsp;": " ",
        "&Eacute;": "É", "&Oacute;": "Ó", "&Uacute;": "Ú", "&Iacute;": "Í",
    }
    for ent, ch in entities.items():
        s = s.replace(ent, ch)
    return s


def strip_tags(s):
    return re.sub(r"<[^>]+>", "", s).strip()


def fetch_report(year, nu_ciclo_vida, nu_indice_cri, nu_indice_ado, sexo,
                 tp_filtro="E", co_visualizacao="2",
                 nu_idade_inicio="", nu_idade_fim="", retries=3):
    params = {
        "tpRelatorio": "2",
        "coVisualizacao": str(co_visualizacao),
        "nuAno": str(year),
        "nuMes[]": "99",
        "tpFiltro": tp_filtro,
        "coRegiao": "99",
        "coUfIbge": "",
        "coMunicipioIbge": "",
        "noRegional": "",
        "st_cobertura": "99",
        "nu_ciclo_vida": str(nu_ciclo_vida),
        "nu_idade_inicio": str(nu_idade_inicio),
        "nu_idade_fim": str(nu_idade_fim),
        "nu_indice_cri": str(nu_indice_cri),
        "nu_indice_ado": str(nu_indice_ado),
        "nu_idade_ges": "99",
        "ds_sexo2": str(sexo),
        "ds_raca_cor2": "99",
        "co_sistema_origem": "0",
        "CO_POVO_COMUNIDADE": "TODOS",
        "CO_ESCOLARIDADE": "TODOS",
        "verTela": "",
    }
    for attempt in range(retries):
        try:
            resp = requests.post(REPORT_URL, data=params, timeout=45)
            resp.raise_for_status()
            return resp.text
        except requests.RequestException as exc:
            if attempt < retries - 1:
                time.sleep(2 ** attempt)
            else:
                raise RuntimeError(f"API error after {retries} retries: {exc}") from exc


def _parse_location(cells):
    """Return (loc, vals) by detecting row type from cell pattern."""
    if not cells:
        return None, None
    if "TOTAL BRASIL" in cells[0]:
        # Brazil total row from tpFiltro=R: ['TOTAL BRASIL', n, %, ...]
        return "BR", cells[1:]
    if len(cells) > 1 and "TOTAL REGI" in cells[1]:
        # Regional total row from tpFiltro=E: [num, 'TOTAL REGIÃO X', n, %, ...]
        region_raw = unescape(cells[1]).replace("TOTAL REGIÃO ", "").strip()
        loc = REGION_MAP.get(region_raw.upper(), region_raw)
        return loc, cells[2:]
    if len(cells) > 1 and cells[0].upper() in REGION_MAP and len(cells) > 2:
        # Region row from tpFiltro=R: [num, region_name, n, %, ...]  or state row: [region, uf_num, uf_2char, ...]
        # Distinguish: if cells[2] is a 2-char alpha string it's a state row
        if len(cells[2]) == 2 and cells[2].isalpha():
            return cells[2].upper(), cells[3:]
        # Otherwise it's a region row from tpFiltro=R: [region_code_num, region_name, n, %, ...]
        region_name = cells[0].upper()
        loc = REGION_MAP.get(region_name, region_name)
        return loc, cells[1:]
    # Region row from tpFiltro=R with numeric code: [num, region_name, vals...]
    if len(cells) > 1 and cells[1].upper() in REGION_MAP:
        loc = REGION_MAP[cells[1].upper()]
        return loc, cells[2:]
    return None, None


def parse_crianca_row(cells):
    """
    Columns: magreza_acentuada, magreza, eutrofia, risco_sobrepeso, sobrepeso, obesidade, total
    """
    if len(cells) < 10:
        return None, None

    loc, vals = _parse_location(cells)
    if loc is None or not vals:
        return None, None

    if len(vals) < 13:
        return None, None

    n_ma = clean_number(vals[0])
    n_m = clean_number(vals[2])
    n_e = clean_number(vals[4])
    n_rs = clean_number(vals[6])
    n_s = clean_number(vals[8])
    n_o = clean_number(vals[10])
    total = clean_number(vals[12])

    desnut = n_ma + n_m
    excesso = n_rs + n_s + n_o

    record = {
        "magreza_acentuada": n_ma,
        "magreza": n_m,
        "eutrofia": n_e,
        "risco_sobrepeso": n_rs,
        "sobrepeso": n_s,
        "obesidade": n_o,
        "total": total,
        "desnutricao": desnut,
        "excesso": excesso,
        "desnutricao_pct": round(desnut / total * 100, 2) if total else 0,
        "eutrofia_pct": round(n_e / total * 100, 2) if total else 0,
        "excesso_pct": round(excesso / total * 100, 2) if total else 0,
    }
    return loc, record


def parse_adolescente_row(cells):
    """
    Columns: magreza_acentuada, magreza, eutrofia, sobrepeso, obesidade, obesidade_grave, total
    """
    if len(cells) < 10:
        return None, None

    loc, vals = _parse_location(cells)
    if loc is None or not vals:
        return None, None

    if len(vals) < 13:
        return None, None

    n_ma = clean_number(vals[0])
    n_m = clean_number(vals[2])
    n_e = clean_number(vals[4])
    n_s = clean_number(vals[6])
    n_o = clean_number(vals[8])
    n_og = clean_number(vals[10])
    total = clean_number(vals[12])

    desnut = n_ma + n_m
    excesso = n_s + n_o + n_og

    record = {
        "magreza_acentuada": n_ma,
        "magreza": n_m,
        "eutrofia": n_e,
        "sobrepeso": n_s,
        "obesidade": n_o,
        "obesidade_grave": n_og,
        "total": total,
        "desnutricao": desnut,
        "excesso": excesso,
        "desnutricao_pct": round(desnut / total * 100, 2) if total else 0,
        "eutrofia_pct": round(n_e / total * 100, 2) if total else 0,
        "excesso_pct": round(excesso / total * 100, 2) if total else 0,
    }
    return loc, record


def parse_html_table(html, parser_fn):
    tbody = re.search(r"<tbody>(.*?)</tbody>", html, re.DOTALL)
    if not tbody:
        return {}

    result = {}
    rows = re.findall(r"<tr[^>]*>(.*?)</tr>", tbody.group(1), re.DOTALL)
    for row in rows:
        raw_cells = re.findall(r"<td[^>]*>(.*?)</td>", row, re.DOTALL)
        cells = [unescape(strip_tags(c)) for c in raw_cells]
        if not cells:
            continue
        loc, record = parser_fn(cells)
        if loc and record:
            result[loc] = record

    return result


def combine_crianca_adolescente(crianca, adolescente):
    """Sum criança + adolescente data per location."""
    all_locs = set(crianca) | set(adolescente)
    result = {}
    for loc in all_locs:
        c = crianca.get(loc, {})
        a = adolescente.get(loc, {})
        total = c.get("total", 0) + a.get("total", 0)
        desnut = c.get("desnutricao", 0) + a.get("desnutricao", 0)
        eutrofia = c.get("eutrofia", 0) + a.get("eutrofia", 0)
        excesso = c.get("excesso", 0) + a.get("excesso", 0)
        if total == 0:
            continue
        result[loc] = {
            "total": total,
            "desnutricao": desnut,
            "eutrofia": eutrofia,
            "excesso": excesso,
            "desnutricao_pct": round(desnut / total * 100, 2),
            "eutrofia_pct": round(eutrofia / total * 100, 2),
            "excesso_pct": round(excesso / total * 100, 2),
        }
    return result


def fetch_age_group(year, nu_ciclo_vida, nu_indice_cri, nu_indice_ado, parser_fn, label,
                    nu_idade_inicio="", nu_idade_fim=""):
    group_data = {}
    for sex_name, sex_code in SEX_OPTIONS.items():
        print(f"  Fetching {label} / {sex_name}...", end=" ", flush=True)
        # State-level query: gives UF rows + regional totals (BR row is 0 here)
        html_states = fetch_report(
            year, nu_ciclo_vida, nu_indice_cri, nu_indice_ado, sex_code,
            tp_filtro="E", co_visualizacao="2",
            nu_idade_inicio=nu_idade_inicio, nu_idade_fim=nu_idade_fim,
        )
        parsed = parse_html_table(html_states, parser_fn)
        time.sleep(0.3)
        # Regional query: gives region rows + valid TOTAL BRASIL
        html_regions = fetch_report(
            year, nu_ciclo_vida, nu_indice_cri, nu_indice_ado, sex_code,
            tp_filtro="R", co_visualizacao="1",
            nu_idade_inicio=nu_idade_inicio, nu_idade_fim=nu_idade_fim,
        )
        parsed_regions = parse_html_table(html_regions, parser_fn)
        # Merge: regions/BR from regional query override (state query has 0 for BR)
        for loc, rec in parsed_regions.items():
            if rec.get("total", 0) > 0:
                parsed[loc] = rec
        print(f"{len(parsed)} locations")
        group_data[sex_name] = parsed
        time.sleep(0.3)
    return group_data


def main():
    parser = argparse.ArgumentParser(description="Fetch SISVAN 2025 data from SISAPS portal.")
    parser.add_argument("--year", type=int, default=2025)
    parser.add_argument("--output", default="data/sisvan_2025.json")
    args = parser.parse_args()

    print(f"Fetching SISVAN {args.year} data from {REPORT_URL}")

    def fetch_c(label, inicio, fim, step):
        print(f"\n[{step}] Crianças ({label}) - IMC x Idade")
        return fetch_age_group(
            args.year, nu_ciclo_vida=1, nu_indice_cri=4, nu_indice_ado=1,
            parser_fn=parse_crianca_row, label=label,
            nu_idade_inicio=inicio, nu_idade_fim=fim,
        )

    crianca_0_6m = fetch_c("0 a <6 meses",   inicio=0, fim=1,  step="1/12")
    crianca_0_2  = fetch_c("0 a <2 anos",     inicio=0, fim=2,  step="2/12")
    crianca_0_4  = fetch_c("0 a <5 anos",     inicio=0, fim=5,  step="3/12")
    crianca_6m_2 = fetch_c("6m a <2 anos",    inicio=1, fim=2,  step="4/12")
    crianca_6m_5 = fetch_c("6m a <5 anos",    inicio=1, fim=5,  step="5/12")
    crianca_2_4  = fetch_c("2 a <5 anos",     inicio=2, fim=5,  step="6/12")
    crianca_5_6  = fetch_c("5 a <7 anos",     inicio=5, fim=7,  step="7/12")
    crianca_5_9  = fetch_c("5 a <10 anos",    inicio=5, fim=10, step="8/12")
    crianca_7_9  = fetch_c("7 a <10 anos",    inicio=7, fim=10, step="9/12")

    print("\n[10/12] Adolescentes (10 a 19 anos) - IMC x Idade")
    adolescente_data = fetch_age_group(
        args.year, nu_ciclo_vida=2, nu_indice_cri=1, nu_indice_ado=2,
        parser_fn=parse_adolescente_row, label="adolescente",
        nu_idade_inicio=10, nu_idade_fim=20,
    )

    print("\n[11/12] Combinando grupos...")
    crianca_0_9 = {}
    todos_data = {}
    for sex in SEX_OPTIONS:
        crianca_0_9[sex] = combine_crianca_adolescente(
            crianca_0_4.get(sex, {}), crianca_5_9.get(sex, {}),
        )
        todos_data[sex] = combine_crianca_adolescente(
            crianca_0_9[sex], adolescente_data.get(sex, {}),
        )

    print("\n[12/12] Salvando JSON...")
    output = {
        "metadata": {
            "year": args.year,
            "source": "SISVAN - Relatórios Públicos (sisaps.saude.gov.br)",
            "generated_at": date.today().isoformat(),
            "regions": REGION_LABELS,
            "ufs": UF_NAMES,
            "uf_regions": UF_REGIONS,
            "age_groups": {
                "crianca_0_6m": "Menos de 6 meses",
                "crianca_0_2":  "Menos de 2 anos",
                "crianca_0_4":  "De 0 até 4 anos",
                "crianca_6m_2": "6 meses a 1 ano",
                "crianca_6m_5": "6 meses a 4 anos",
                "crianca_2_4":  "2 a 4 anos",
                "crianca_5_6":  "5 a 6 anos",
                "crianca_5_9":  "De 5 até 9 anos",
                "crianca_7_9":  "7 a 9 anos",
                "crianca_0_9":  "De 0 até 9 anos",
                "adolescente":  "De 10 até 19 anos",
                "todos":        "De 0 a 19 anos",
            },
        },
        "crianca_0_6m": crianca_0_6m,
        "crianca_0_2":  crianca_0_2,
        "crianca_0_4":  crianca_0_4,
        "crianca_6m_2": crianca_6m_2,
        "crianca_6m_5": crianca_6m_5,
        "crianca_2_4":  crianca_2_4,
        "crianca_5_6":  crianca_5_6,
        "crianca_5_9":  crianca_5_9,
        "crianca_7_9":  crianca_7_9,
        "crianca_0_9":  crianca_0_9,
        "adolescente":  adolescente_data,
        "todos":        todos_data,
    }

    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)

    print(f"\nSaved to {out_path}")

    # Print summary
    br = output["todos"]["todos"].get("BR", {})
    if br:
        print(f"\nBrasil (0-19 anos) - 2025:")
        print(f"  Total: {br['total']:,}")
        print(f"  Desnutrição: {br['desnutricao_pct']:.1f}%")
        print(f"  Peso Adequado: {br['eutrofia_pct']:.1f}%")
        print(f"  Excesso de Peso: {br['excesso_pct']:.1f}%")


if __name__ == "__main__":
    main()
