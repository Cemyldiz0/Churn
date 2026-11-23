"""
CLI:  python -m cuvio.synth --input data/raw/Data_2025.xlsx --target churn --rows 30000
Çıktı varsayılan olarak data/synthetic/<ad>_synthetic_<satır>.xlsx ve yanında kalite raporu (.quality.json).
Gerçek veri dosyasına dokunulmaz.
"""
import argparse
import sys
from pathlib import Path

from ..core.config import Paths
from ..core.helpers import JsonIO, TableIO
from .generator import TabularSynthesizer, quality_report


def main(argv=None) -> None:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="Cuvio sentetik veri üretici")
    ap.add_argument("--input", required=True)
    ap.add_argument("--target", default=None)
    ap.add_argument("--rows", type=int, default=30000)
    ap.add_argument("--out", default=None)
    ap.add_argument("--seed", type=int, default=42)
    a = ap.parse_args(argv)

    src = Path(a.input)
    real = TableIO.read(src)
    syn_gen = TabularSynthesizer(target=a.target, random_state=a.seed).fit(real)
    p = syn_gen.plan
    print(f"[plan] kök kolon: {len(p.roots)} · türetilen: {p.derived} · kimlik: {p.id_like} · kısıt: {p.constraints}")
    syn = syn_gen.sample(a.rows)
    out = Path(a.out) if a.out else Paths().root / "data" / "synthetic" / f"{src.stem}_synthetic_{a.rows}{src.suffix}"
    TableIO.write(syn, out)
    rep = quality_report(real, syn, a.target, p, a.seed)
    JsonIO.write({"source": str(src), "plan": p.__dict__, **rep}, out.with_suffix(".quality.json"))
    print(f"[out] {out}  ({len(syn)} satır × {syn.shape[1]} kolon)")
    for k in ("ks_mean", "tv_mean", "corr_mean_abs_diff", "corr_max_abs_diff", "discriminator_auc", "exact_copies_of_real_rows", "target_rate", "utility", "derived_consistent", "constraints_hold"):
        if k in rep: print(f"  {k}: {rep[k]}")


main()
