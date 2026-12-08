"""ScoringService – tekil tahmin + SHAP + öneri, what-if, toplu skorlama."""
from __future__ import annotations

import json
from datetime import datetime

import numpy as np
import pandas as pd

from ..population import PopulationStore
from ..state import AppState


class ScoringService:
    PREVIEW_ROWS = 200
    ROW_ID = "row"                   # id column added to the output when the upload has none

    def __init__(self, state: AppState) -> None:
        self.s = state

    def predict_one(self, customer: dict, model: str | None = None, top: int = 8) -> dict:
        s = self.s
        key = s.resolve_model(model)
        b = s.models[key]
        X = s.frame_from_input(customer)
        prob = float(b.predict_proba(X)[0])
        level = s.bander.level(prob)
        seg_col = s.segment_column
        segment = str(X[seg_col].iloc[0]) if seg_col and seg_col in X else None
        explainer = s.explainer(key)
        return {"model": key, "model_label": b.label, "churn_prob": prob, "risk_level": level,
                "threshold": s.store.threshold, "flagged": prob >= s.store.threshold,
                "base_value": explainer.base_value, "shap_top": explainer.explain_one(X, top),
                "segment": segment, "recommendation": s.recommend(segment, level)}

    def whatif(self, customer: dict, overrides: dict, model: str | None = None) -> dict:
        key = self.s.resolve_model(model)
        b = self.s.models[key]
        base = float(b.predict_proba(self.s.frame_from_input(customer))[0])
        new = float(b.predict_proba(self.s.frame_from_input({**customer, **overrides}))[0])
        return {"model": key, "base_prob": base, "new_prob": new, "delta": new - base, "changed_fields": overrides}

    def batch(self, df_raw: pd.DataFrame, model: str | None = None, filename: str | None = None, use_as_current: bool = False) -> dict:
        s = self.s
        key = s.resolve_model(model)
        features = s.frame_from_raw(df_raw)
        p = s.models[key].predict_proba(features)
        out = s.data.cleaner.transform(df_raw).copy()
        out["churn_prob"] = np.round(p, 4)
        out["risk_level"] = s.bander.levels(p)
        out["flagged"] = p >= s.store.threshold
        seg_col = s.segment_column if s.segment_column in features else None
        seg = features[seg_col].astype(str).to_numpy() if seg_col else np.full(len(out), None)
        rules = {k: s.recommend(k[0], k[1])["action"] for k in set(zip(seg, out["risk_level"]))}
        out["suggested_action"] = [rules[k] for k in zip(seg, out["risk_level"])]
        id_col = s.schema.id_column
        has_id = bool(id_col and id_col in df_raw)
        ids = df_raw[id_col].astype(str).tolist() if has_id else [f"Row {i + 1}" for i in range(len(df_raw))]
        if has_id and id_col not in out:
            out.insert(0, id_col, df_raw[id_col].to_numpy())
        elif not has_id:
            id_col = self.ROW_ID
            out.insert(0, id_col, ids)
        meta = {"model": key, "n_rows": int(len(out)), "risk_counts": out["risk_level"].value_counts().to_dict(),
                "flagged": int(out["flagged"].sum()), "avg_prob": float(p.mean()), "created_at": datetime.now().isoformat(timespec="seconds"),
                "filename": filename, "id_column": id_col}
        job_id = s.jobs.save(out, meta, features.reset_index(drop=True).assign(**{PopulationStore.ID: ids}))
        if use_as_current:
            s.set_population(features, ids, {"filename": filename, "created_at": meta["created_at"], "job_id": job_id})
        meta["is_current"] = use_as_current
        # preview = the riskiest rows, so a very large list still shows the customers that matter
        return {"job_id": job_id, **meta, **self._preview(out)}

    def _preview(self, out: pd.DataFrame) -> dict:
        top = out.sort_values("churn_prob", ascending=False).head(self.PREVIEW_ROWS)
        return {"columns": list(out.columns), "preview": json.loads(top.to_json(orient="records", date_format="iso"))}

    def job(self, job_id: str) -> dict:
        """The same payload the upload returned, rebuilt from disk: lets the page restore its list after a reload."""
        s = self.s
        meta = s.jobs.meta(job_id)
        return {**meta, "is_current": s.population_info().get("job_id") == job_id, **self._preview(pd.read_csv(s.jobs.path(job_id)))}

    # ── one customer by id ─────────────────────────────────────────────────
    def _find(self, customer_id: str, key: str, job_id: str | None) -> tuple[pd.DataFrame, float | None, str] | None:
        """(feature row, known score, where it was found). Looks in the given scored list, then the current list, then history."""
        s = self.s; cid = str(customer_id).strip()
        frames = []
        if job_id:
            try:
                frames.append((s.jobs.features(job_id), "scored list"))
            except FileNotFoundError:
                pass
        if s._uploaded is not None:
            frames.append((s._uploaded[0], "current customer list"))
        for df, where in frames:
            hit = df[df[PopulationStore.ID].astype(str) == cid]
            if len(hit):
                return hit.iloc[[0]].drop(columns=[PopulationStore.ID]), None, where
        ref_ids = s._reference_ids()
        hit = ref_ids[ref_ids.astype(str) == cid]
        if not len(hit):
            return None
        pos = s.reference.index.get_loc(hit.index[0])
        row = s.reference.iloc[[pos]]
        left = bool(row[s.schema.target].iloc[0])
        # history rows were used for training: show the honest out-of-fold score, the same one Overview uses
        return row, float(s.oof_scores(key)[pos]), "training data (already left)" if left else "training data"

    def customer(self, customer_id: str, model: str | None = None, job_id: str | None = None, top: int = 8) -> dict:
        s = self.s; key = s.resolve_model(model); b = s.models[key]
        found = self._find(customer_id, key, job_id)
        if found is None:
            raise KeyError(f"No customer with id {customer_id} in the scored list or the training data.")
        X, known, where = found
        prob = float(b.predict_proba(X)[0]) if known is None else known
        level = s.bander.level(prob)
        seg_col = s.segment_column
        segment = str(X[seg_col].iloc[0]) if seg_col and seg_col in X else None
        explainer = s.explainer(key)
        shap_top = explainer.explain_one(X, top)
        values = {}
        for c in s.input_columns():
            if c in X:
                v = X[c].iloc[0]
                values[c] = None if pd.isna(v) else (v.item() if hasattr(v, "item") else str(v))
        return {"id": str(customer_id).strip(), "source": where, "customer": values,
                "prediction": {"model": key, "model_label": b.label, "churn_prob": prob, "risk_level": level,
                               "threshold": s.store.threshold, "flagged": prob >= s.store.threshold,
                               "base_value": explainer.base_value, "shap_top": shap_top,
                               "segment": segment, "recommendation": s.recommend(segment, level)}}

    # ── a group of customers (e.g. every high-risk row of a scored list) ───
    SHAP_SAMPLE = 60

    def group(self, model: str | None = None, job_id: str | None = None, ids: list[str] | None = None, risk_level: str | None = None) -> dict:
        """Aggregate picture of a selected group. Cost does not grow with the group: sums and counts use every row,
        the drivers come from a fixed-size sample."""
        s = self.s; key = s.resolve_model(model)
        if job_id:
            df = s.jobs.features(job_id)
            p = s.models[key].predict_proba(df)
            all_ids = df[PopulationStore.ID].astype(str)
        else:
            df, p, all_ids = s.current(key)
            all_ids = all_ids.astype(str)
        levels = np.array(s.bander.levels(p))
        mask = np.isin(all_ids.to_numpy(), [str(i) for i in ids]) if ids else (levels == risk_level if risk_level else np.ones(len(df), dtype=bool))
        if not mask.any():
            raise ValueError("No customers match this selection.")
        g, gp = df.loc[mask], p[mask]
        value_col = s.value_column if s.value_column in df else None
        seg_col = s.segment_column if s.segment_column in df else None
        out = {"selection": "hand-picked customers" if ids else (f"all {risk_level} risk customers" if risk_level else "all customers"),
               "customers": int(mask.sum()), "list_size": int(len(df)), "avg_churn_prob": float(gp.mean()),
               "expected_churners": float(gp.sum()), "risk_counts": pd.Series(levels[mask]).value_counts().to_dict(),
               "value_label": s.namer(key).display(value_col) if value_col else None,
               "value_total": float(g[value_col].sum()) if value_col else None,
               "expected_value_loss": float((np.clip(g[value_col].fillna(0).to_numpy(dtype=float), 0, None) * gp).sum()) if value_col else None,
               "segments": [], "drivers": []}
        if seg_col:
            lv = pd.Series(levels[mask], index=g.index)
            for seg, sub in g.assign(_p=gp).groupby(seg_col, observed=True):
                level = lv.loc[sub.index].mode().iloc[0]
                rec = s.recommend(str(seg), level)
                out["segments"].append({"segment": str(seg), "customers": int(len(sub)), "avg_churn_prob": float(sub["_p"].mean()),
                                        "avg_value": float(sub[value_col].mean()) if value_col else None, "typical_risk": level,
                                        "action": rec["action"], "priority": rec["priority"], "unit_cost": rec.get("cost"),
                                        "expected_uplift": rec.get("expected_retention_uplift")})
            out["segments"].sort(key=lambda r: -r["customers"])
        sample = g.sample(n=min(self.SHAP_SAMPLE, len(g)), random_state=s.settings.random_state)
        try:
            sv = s.explainer(key).values(sample.drop(columns=[PopulationStore.ID], errors="ignore"))
            top_reason = sv.idxmax(axis=1).value_counts()
            for feat, v in sv.mean().sort_values(ascending=False).head(6).items():
                if v <= 0:
                    break
                out["drivers"].append({"display": s.namer(key).display(feat), "avg_points": float(v),
                                       "main_reason_share": float(top_reason.get(feat, 0) / len(sv))})
            out["drivers_sample"] = int(len(sample))
        except Exception:
            pass
        return out
