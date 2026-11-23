"""Uçtan uca deneme: yükle → analiz → onay → eğitim. Kullanım: python scripts/e2e_try.py <dosya> [quick]"""
import sys, time, json, warnings
warnings.filterwarnings("ignore"); sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from pathlib import Path
from cuvio.datasets import DatasetStore, DatasetPipeline
store = DatasetStore(Path(sys.argv[2])); pipe = DatasetPipeline(store)
f = Path(sys.argv[1]); rec = store.create(f.read_bytes(), f.name); i = rec["id"]; print("id", i, rec["rows"], rec["columns"])
t = time.time(); man = pipe.analyze(i, use_llm=False); print("analyze", round(time.time()-t, 1), "s  target", man.target)
man.approve(); store.save_manifest(i, man); store.update(i, status="approved")
t = time.time(); s = pipe.train(i, quick="quick" in sys.argv, progress=lambda p, st: print(f"   [{p:3d}%] {st}", flush=True))
print("train", round(time.time()-t, 1), "s")
print(json.dumps({k: {m: round(v, 4) for m, v in r["test"].items()} | {"alg": r["algorithm"]} for k, r in s["registry"].items()}, indent=1))
print("produced:", s["features_produced"]); print("skipped:", s["features_skipped"]); print("dropped:", s["clean_report"]["dropped_columns"])
print("\n".join(l for l in s["log"] if "uyarı" in l or "bilgi" in l or "segments" in l))
