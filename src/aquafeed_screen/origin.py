"""Ingredient-origin scenarios (Section 2.5.1).

The LCA coefficients of one ingredient (fishmeal and fish oil together, as co-products) are replaced by those of an
alternative country of origin. The effect on formulation selection is measured in two ways:

* re-ranking: the candidates of the main analysis are re-evaluated and re-ranked with the replaced coefficients,
  which isolates the effect of origin on which formulations are selected;
* re-screening: the whole screening is repeated (reference diets, candidate generation, evaluation and
  classification), so that candidates optimised for the replaced coefficients can enter.

Prices, compositions and inclusion limits are not changed.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .data import FISHMEAL, IMPACTS, IngredientDB
from .evaluation import Rules, evaluate, evaluate_full, rank_robust
from .formulation import MixSettings, NutrientSpec, VertexSettings, candidate_model, generate_candidates, reference_diets


def load_origins(path) -> pd.DataFrame:
    """Columns: name (as in the ingredient database), country, and the seven impact columns."""
    o = pd.read_csv(path)
    o["name"] = o["name"].astype(str).str.strip()
    o["country"] = o["country"].astype(str).str.strip()
    return o


def with_origin(db: IngredientDB, origins: pd.DataFrame, choice: dict[str, str]) -> IngredientDB:
    t = db.table.copy()
    for name, country in choice.items():
        row = origins[(origins.name == name) & (origins.country == country)]
        if len(row) != 1:
            raise KeyError(f"no unique origin entry for {name}, {country}")
        t.loc[t["name"] == name, IMPACTS] = row[IMPACTS].to_numpy(float)
    return IngredientDB(t)


def run_scenarios(db: IngredientDB, spec: NutrientSpec, rules: Rules, cfg: dict, origins: pd.DataFrame,
                  scenarios: list[dict], cand_base: pd.DataFrame) -> pd.DataFrame:
    """cand_base: candidate compositions of the main analysis (formula_id and one column per ingredient).
    The first scenario must be the base case (no change). top20_{indicator}_mean: mean impact per kg feed of the
    re-screened top 20, calculated with the coefficients of the scenario."""
    r, cc = cfg["reference"], cfg["candidates"]
    vs = VertexSettings(cc["n_random_objectives"], cc["eps_rel"], cc["dedup_decimals"], cc["vertex_seed"])
    ms = MixSettings(cc["n_combinations"], cc["k_min"], cc["k_max"], cc["mix_seed"])
    Xb_all = cand_base.set_index("formula_id")[db.names]
    rows = []
    base_ids = base_best = X_top_base = None
    for sc in scenarios:
        choice = dict(sc["set"])
        d = with_origin(db, origins, choice) if choice else db
        ref = reference_diets(d, spec, r["fishmeal_levels"], r["labels"])
        xb = ref.loc[r["benchmark"]].to_numpy(float)
        ev_ref = evaluate(d, ref.to_numpy(float), xb, rules).set_index(ref.index)
        m = candidate_model(d, spec, xb, cc["fishmeal_min"], cc["fishmeal_max"])
        cand = generate_candidates(m, xb, vs, ms)
        evf = evaluate_full(d, cand, xb, rules, spec.premix_kg, spec.premix_dm)
        rk = rank_robust(evf)
        top = rk.head(20)
        Xt = cand.set_index("formula_id").loc[top.formula_id, d.names].to_numpy(float)
        fm = Xt[:, d.idx(FISHMEAL)]
        # re-ranking of the main-analysis candidates with the replaced coefficients
        rr = rank_robust(evaluate_full(d, cand_base, xb, rules, spec.premix_kg, spec.premix_dm))
        rr_ids = list(rr.formula_id)
        if base_ids is None:  # first scenario is the base case
            base_ids = rr_ids[:20]
            X_top_base = Xb_all.loc[base_ids].to_numpy(float)
            base_best = X_top_base[0]
        eb = evaluate(d, X_top_base, xb, rules)
        # rank of the base best formulation among the robust candidates of the re-screening
        Xr = cand.set_index("formula_id").loc[rk.formula_id, d.names].to_numpy(float)
        hit = np.flatnonzero(np.abs(Xr - base_best).max(axis=1) < 0.5)
        cols = [d.idx(n) for n in choice]
        Xc = cand[d.names].to_numpy(float)[:, cols]
        used = lambda M: int((M > 0.05).any(axis=1).sum()) if cols else 0  # noqa: E731
        row = {"scenario": sc["label"], "n_candidates": len(cand), "n_robust": int(evf.robust.sum()),
               "best_score": float(top.cleaner_score.iloc[0]),
               "top20_fishmeal_min_kg_t": float(fm.min()), "top20_fishmeal_max_kg_t": float(fm.max()),
               "top20_n_reducing_all_seven": int((top[[f"{k}_change_pct" for k in IMPACTS]] < 0).all(axis=1).sum()),
               "top20_cost_change_min_pct": float(top.cost_change_pct.min()), "top20_cost_change_max_pct": float(top.cost_change_pct.max()),
               "top20_mean_env_change_min_pct": float(top.mean_env_change_pct.min()),
               "top20_mean_env_change_max_pct": float(top.mean_env_change_pct.max()),
               "top20_gwp_change_min_pct": float(top.gwp_change_pct.min()), "top20_gwp_change_max_pct": float(top.gwp_change_pct.max()),
               "rerank_top20_retained": len(set(rr_ids[:20]) & set(base_ids)),
               "rerank_base_best_rank": rr_ids.index(base_ids[0]) + 1 if base_ids[0] in rr_ids else None,
               "rescreen_top20_retained": int(sum((np.abs(Xt[:, None, :] - X_top_base[None, :, :]).max(axis=2) < 0.5).any(axis=1))),
               "rescreen_base_best_rank": int(hit[0]) + 1 if len(hit) else None,
               "changed_base_top20_mean_kg_t": float(X_top_base[:, cols].sum(axis=1).mean()) if cols else 0.0,
               "changed_rerank_top20_mean_kg_t": float(Xb_all.loc[rr_ids[:20]].to_numpy(float)[:, cols].sum(axis=1).mean()) if cols else 0.0,
               "changed_rescreen_top20_mean_kg_t": float(Xt[:, cols].sum(axis=1).mean()) if cols else 0.0,
               "rescreen_max_inclusion_shift_kg_t": float(np.abs(Xt.mean(axis=0) - X_top_base.mean(axis=0)).max()),
               "changed_FM35_kg_t": float(ref.loc["FM35"].to_numpy(float)[cols].sum()) if cols and "FM35" in ref.index else 0.0,
               "reference_diets_using_changed": used(ref.to_numpy(float)[:, cols]) if cols else 0,
               "candidates_using_changed": used(Xc), "top20_using_changed": used(Xt[:, cols]) if cols else 0,
               "top20_max_changed_kg_t": float(Xt[:, cols].max()) if cols else 0.0,
               **{f"top20_{k}_mean": float(top[k].mean()) for k in IMPACTS},
               "base_top20_n_robust": int(eb.robust.sum()),
               "base_top20_n_reducing_all_seven": int((eb[[f"{k}_change_pct" for k in IMPACTS]] < 0).all(axis=1).sum())}
        for diet in [x for x in r["labels"] if x != r["benchmark"]]:
            for k in IMPACTS + ["mean_env"]:
                row[f"{diet}_{k}_change_pct"] = float(ev_ref.loc[diet, f"{k}_change_pct"])
        rows.append(row)
    return pd.DataFrame(rows)
