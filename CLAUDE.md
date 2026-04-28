# Desiderata – Panorama Estado Nutricional

Replica do [Panorama Obesidade Infantil](https://panorama.obesidadeinfantil.org.br/) com dados SISVAN atualizados. Exibe indicadores de estado nutricional (desnutrição, eutrofia, excesso de peso) para crianças e adolescentes de 0 a 19 anos no Brasil.

## Estrutura do projeto

```
desiderata/
├── index.html          # UI principal (filtros + cards)
├── index.css           # Glassmorphism, Inter + Outfit fonts
├── script.js           # Lógica de filtros e renderização
├── data/
│   └── sisvan_2025.json   # JSON pré-agregado gerado pelo script Python
└── scripts/
    └── fetch_panorama.py  # Pipeline de coleta de dados do SISVAN
```

## Fonte de dados

**URL:** `https://sisaps.saude.gov.br/sisvan/relatoriopublico/estadonutricional`

- Endpoint POST que retorna tabelas HTML pré-agregadas
- **NÃO** usar `https://apidadosabertos.saude.gov.br/sisvan/estado-nutricional` — essa API retorna registros individuais, exigiria milhões de requisições paginadas
- O portal retorna **zeros para sexo e raça/cor desagregados** (ds_sexo2=2, ds_raca_cor2≠99) — apenas `todos` (ds_sexo2=1, ds_raca_cor2=99) tem dados válidos

## Gerar/atualizar os dados

```bash
pip install requests
python scripts/fetch_panorama.py
# opcional:
python scripts/fetch_panorama.py --year 2025 --output data/sisvan_2025.json
```

O script faz 22 requisições HTTP (11 grupos etários × 2 tpFiltro) e salva `data/sisvan_2025.json`.

## Parâmetros críticos do SISVAN

| Parâmetro | Valor | Descrição |
|-----------|-------|-----------|
| `nu_ciclo_vida` | `1` | Criança |
| `nu_ciclo_vida` | `2` | Adolescente |
| `nu_indice_cri` | `4` | IMC × Idade (crianças) |
| `nu_indice_ado` | `2` | IMC × Idade (adolescentes) |
| `nu_indice_ado` | `1` | Placeholder para queries de crianças (nunca usar 2 em queries de criança) |
| `tpFiltro` | `E` | Retorna linhas por UF + totais regionais (TOTAL BRASIL = 0) |
| `tpFiltro` | `R` | Retorna linhas por região + TOTAL BRASIL válido |
| `coVisualizacao` | `2` | Por estado |
| `coVisualizacao` | `1` | Por região |

**Estratégia two-query merge:** `tpFiltro=E` dá dados válidos de UF mas zeros no TOTAL BRASIL. `tpFiltro=R` dá BR e regiões válidos. Os dois são fundidos no script (`parsed_regions` sobrescreve `parsed` para locs com total > 0).

## Mapeamento completo de faixas etárias (verificado via Playwright)

O portal usa **códigos de referência** (não anos brutos) para `nu_idade_inicio` e `nu_idade_fim`:

| Código | Significado |
|--------|-------------|
| `0` | 0 (nascimento) |
| `1` | 6 meses |
| `2` | 2 anos |
| `5` | 5 anos |
| `7` | 7 anos |
| `10` | 10 anos |
| `20` | 20 anos |

**Combinações válidas de `nu_idade_inicio` → `nu_idade_fim` (UI do portal):**

| inicio | label | fim disponíveis | Peso×Altura |
|--------|-------|-----------------|-------------|
| `0` | 0 | `1` (6m), `2` (<2a), `5` (<5a) | ✓ |
| `1` | 6 meses | `2` (<2a), `5` (<5a) | ✓ |
| `2` | 2 anos | `5` (<5a) | ✓ |
| `5` | 5 anos | `7` (<7a), `10` (<10a) | ❌ desabilitado |
| `7` | 7 anos | `10` (<10a) | ❌ desabilitado |

Adolescente (`nu_ciclo_vida=2`) usa `nu_idade_inicio=10, nu_idade_fim=20` — valores API-level não expostos na UI.

**Todos os grupos etários coletados:**

| Chave JSON | nu_idade_inicio | nu_idade_fim | Faixa real |
|------------|----------------|--------------|------------|
| `crianca_0_6m` | `0` | `1` | < 6 meses |
| `crianca_0_2` | `0` | `2` | < 2 anos |
| `crianca_0_4` | `0` | `5` | < 5 anos (0–4 anos) |
| `crianca_6m_2` | `1` | `2` | 6 meses a < 2 anos |
| `crianca_6m_5` | `1` | `5` | 6 meses a < 5 anos |
| `crianca_2_4` | `2` | `5` | 2 a < 5 anos |
| `crianca_5_6` | `5` | `7` | 5 a < 7 anos |
| `crianca_5_9` | `5` | `10` | < 10 anos (5–9 anos) |
| `crianca_7_9` | `7` | `10` | 7 a < 10 anos |
| `crianca_0_9` | — | — | calculado: crianca_0_4 + crianca_5_9 |
| `adolescente` | `10` | `20` | 10–19 anos |
| `todos` | — | — | calculado: crianca_0_9 + adolescente |

## Estrutura do JSON gerado

```json
{
  "metadata": { "year": 2025, "source": "...", "generated_at": "...", ... },
  "crianca_0_6m": { "todos": { "BR": {...}, "SP": {...}, "N": {...}, ... } },
  "crianca_0_2":  { "todos": { ... } },
  "crianca_0_4":  { "todos": { ... } },
  "crianca_6m_2": { "todos": { ... } },
  "crianca_6m_5": { "todos": { ... } },
  "crianca_2_4":  { "todos": { ... } },
  "crianca_5_6":  { "todos": { ... } },
  "crianca_5_9":  { "todos": { ... } },
  "crianca_7_9":  { "todos": { ... } },
  "crianca_0_9":  { "todos": { ... } },
  "adolescente":  { "todos": { ... } },
  "todos":        { "todos": { ... } }
}
```

Cada registro de localização:
```json
{
  "total": 23342851,
  "desnutricao": 956963,
  "eutrofia": 14672520,
  "excesso": 7713368,
  "desnutricao_pct": 4.1,
  "eutrofia_pct": 62.9,
  "excesso_pct": 33.0,
  "magreza_acentuada": ...,   // só em crianca_*
  "magreza": ...,
  "risco_sobrepeso": ...,      // só em crianca_*
  "sobrepeso": ...,
  "obesidade": ...,
  "obesidade_grave": ...       // só em adolescente
}
```

33 localizações por grupo etário: `BR` + 5 regiões (`N`, `NE`, `SDE`, `S`, `CO`) + 27 UFs.

## Códigos de localização

**IMPORTANTE:** Sudeste é `SDE` (não `SE`), pois `SE` já é Sergipe. Isso é um problema de colisão de chaves — manter `SDE` em todo o código (HTML, JS, Python, JSON).

- HTML `<option value="SDE">Sudeste</option>`
- `LOCATION_LABELS.SDE = "Região Sudeste"` no script.js
- `REGION_MAP["SUDESTE"] = "SDE"` no fetch_panorama.py

## Filtros do frontend

### Filtros ativos (com dados)
- **Local:** Brasil / Região / UF (33 opções)
- **Faixa etária:** todos / crianca_0_6m / crianca_0_2 / crianca_0_4 / crianca_6m_2 / crianca_6m_5 / crianca_2_4 / crianca_5_6 / crianca_5_9 / crianca_7_9 / crianca_0_9 / adolescente

### Filtros de UI sem dados desagregados
- **Sexo:** Todos / Masculino / Feminino — UI presente, sempre usa `todos` internamente
- **Raça/cor:** Todas / Preta / Parda / Branca / Indígena / Amarela — idem

Quando sexo ≠ "todos" ou raça ≠ "todos", o `script.js` exibe o `#filter-notice` avisando que o portal não disponibiliza dados desagregados. Os cards continuam mostrando dados agregados (todos).

## Totais Brasil 2025 (0–19 anos)

| Indicador | N | % |
|-----------|---|---|
| Total acompanhado | 23.342.851 | — |
| Desnutrição | ~956.963 | 4,1% |
| Peso Adequado | ~14.672.520 | 62,9% |
| Excesso de Peso | ~7.713.368 | 33,0% |

## Servir localmente

```bash
# Python (qualquer versão)
python -m http.server 8000
# Depois abrir http://localhost:8000
```

O `fetch("data/sisvan_2025.json")` no script.js requer um servidor HTTP — não funciona via `file://`.

## Dependências

- Python: `requests` (apenas para o script de coleta)
- Frontend: zero dependências JS; Google Fonts (Inter + Outfit) via CDN
