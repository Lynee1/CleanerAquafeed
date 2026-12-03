# Cleaner aquafeed formulation screening

[中文说明](README.zh-CN.md)

Code for the paper A cleaner aquafeed formulation screening framework under nutritional, economic and environmental constraints for largemouth bass.

The framework screens feed formulations for largemouth bass fingerlings (Micropterus salmoides, 10 to 50 g) against a least cost benchmark with 45% fishmeal. It

1. formulates least cost reference diets with 35, 45 and 55% fishmeal by linear programming;
2. generates feasible candidates as LP vertices under varied objective weights and as random convex combinations of these vertices;
3. evaluates cost and seven ReCiPe 2016 midpoint (H) indicators relative to the benchmark, applies a burden shifting penalty and classifies the candidates with four eligibility rules;
4. tests the classification against the rule thresholds, ingredient price uncertainty, LCA coefficient uncertainty and the country of origin of ingredients;
5. compares the top 20 with a direct LP, an iso energetic LP and a weighted sum formulation adapted from Garcia-Launay et al. (2018);
6. predicts the days from 10 to 50 g and the FCR of the reference diets and the robust candidates with a bioenergetic model and, after screening, their forage fish dependency ratios (FFDR) and fish-in:fish-out ratio (FIFO);
7. splits every change in cost and impacts, and every failed rule, into exact ingredient contributions.

Results are given at three levels:

| level | unit |
|---|---|
| ingredient | life cycle coefficients per kg of as fed ingredient at the production gate |
| formulation | upstream impacts of the ingredients in 1 kg of as fed feed |
| predicted production | formulation level impacts multiplied by the predicted FCR, per kg of predicted weight gain |

## Installation

Python 3.11 or later.

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## Running the example

```bash
python scripts/run_pipeline.py --config config/example.toml --out results_example
```

`config/example.toml` uses the example data in `data/example/` and smaller sample sizes, and finishes in a few minutes. The example ingredient database is synthetic: prices and life cycle coefficients were randomly scaled and compositions slightly perturbed, so the results do not reproduce the paper.

To run the case study of the paper, place the ingredient database in `data/ingredient_database.csv` (columns as in the example file) and run

```bash
python scripts/run_pipeline.py --config config/default.toml --out results
```

Stages can be run separately with `--stages formulation uncertainty benchmarks growth attribution origin figures tables`; later stages read the outputs of earlier ones. Every random step has a fixed seed in the configuration file.

## Repository layout

```
config/default.toml          settings of the case study (nutrient limits, rules, seeds, sample sizes)
config/example.toml          the same settings with the example data and smaller samples
data/example/                synthetic example data
src/aquafeed_screen/
    data.py                  loading of the ingredient database
    formulation.py           LP model, reference diets, LP vertices, convex combinations (Eqs. 1 to 12)
    evaluation.py            ratios, burden shifting penalty, cleaner score, rules R1 to R4 (Eqs. 13 to 20)
    uncertainty.py           price and LCA Monte Carlo, threshold sensitivity (Eqs. 21 to 22)
    benchmarks.py            direct LP, iso energetic LP, weighted sum front, inclusion limits
    growth.py                bioenergetic growth model (Eqs. 23 to 25)
    adc_sensitivity.py       growth with largemouth bass ADCs instead of database ADCs
    attribution.py           ingredient contributions and attribution of rule failures (Eqs. 26 to 27)
    origin.py                ingredient-origin scenarios (screening repeated with alternative LCA coefficients)
    figures.py, reporting.py figures and the supplementary workbook
    pipeline.py              run of all stages
scripts/run_pipeline.py      command line entry point
docs/methods.md              equations and their implementation
```

## Input data

The ingredient database has one row per ingredient:

| column | unit | meaning |
|---|---|---|
| `price_cny_t`, `price_low_cny_t`, `price_high_cny_t` | CNY t⁻¹ | base price and the range used in the Monte Carlo analysis |
| `lb_kg_t`, `ub_kg_t` | kg t⁻¹ feed | practical inclusion limits |
| `dm_pct` … `avp_pct` | % as fed | dry matter, crude protein, fibre, lipid, ash, starch, lysine, total and available P |
| `adc_lipid`, `adc_protein` | fraction | digestibility coefficients used by the growth model |
| `de_mj_kg` | MJ kg⁻¹ | digestible energy (reported, not used) |
| `gwp`, `feu`, `meu`, `ta`, `lu`, `wu`, `oft` | per kg ingredient | kg CO₂ eq, kg P eq, kg N eq, kg SO₂ eq, m²a crop eq, m³, kg NOx eq |
| `origin` | text | `animal`, `plant` (plant meals, brans and flours) or `oil`; `plant` ingredients are limited together by `plant_max` |

`data/example/adc_largemouth_bass.csv` lists digestibility coefficients measured in largemouth bass, taken from the studies in `adc_largemouth_bass_references.csv`; they are used only in the ADC sensitivity analysis.

The optional origin file (`origins` in `[data]`) has the columns `name` (as in the ingredient database), `country`, `simapro_process` and the seven impact columns; the scenarios are listed in the `[origin]` section of the configuration. The optional `lca_sources` file (`name`, `simapro_process`, `country`) adds the process and country of each ingredient to Table S2. For the case study neither file is included in the repository (a synthetic origin file for the example is in `data/example/`); without them the corresponding outputs are skipped.

To apply the framework to another species, stage or market, edit the database and the `[nutrients]`, `[reference]`, `[candidates]` and `[growth]` sections of the configuration. The growth parameters are specific to largemouth bass.

## Outputs

| file | content |
|---|---|
| `reference_diets_*.csv` | composition and evaluation of FM35, FM45 and FM55 |
| `candidates_composition.csv`, `candidates_evaluation.csv` | every candidate at the formulation level, its class, P risk and P robust |
| `threshold_*.csv`, `lca_uncertainty_summary.csv`, `price_uncertainty_summary.csv` | robustness analyses |
| `benchmark_*.csv` | direct and iso energetic LP, weighted sum front, inclusion limits, plant meal limit |
| `growth_summary.csv`, `growth_timeseries.csv` | days to 50 g, FCR, feed cost and impacts per kg of predicted gain; FFDR and FIFO (post hoc) |
| `adc_*.csv` | database ADCs against largemouth bass values, and growth with the latter substituted |
| `attribution_*.csv` | ingredient contributions and attribution of rule failures |
| `origin_sensitivity.csv` | results of the ingredient-origin scenarios (written only when an origin file is configured) |
| `figures/` | figures (PNG and SVG) |
| `supplementary_tables.xlsx` | all tables in one workbook |
| `summary.json` | main numbers of the run |

Figures use Times New Roman, or Liberation Serif or TeX Gyre Termes where it is not installed.

## Citation

Please cite the paper (see `CITATION.cff`).

## Licence

PolyForm Noncommercial License 1.0.0, see `LICENSE`. Research, teaching and other noncommercial use is permitted. Please open an issue for questions or problems.
