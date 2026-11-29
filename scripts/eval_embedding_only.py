"""Sözlük katmanı KAPALIYKEN (kolon adları ontolojide hiç yokmuş gibi) embedding tek başına ne kadar doğru?"""
import sys
import warnings

warnings.filterwarnings("ignore"); sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from cuvio.core.helpers import TableIO, TextHelper
from cuvio.nlp import ColumnAnalyzer

an = ColumnAnalyzer()
for path in sys.argv[1:]:
    df = TableIO.read(path)
    ref, _ = an.analyze(df, "x", use_llm=False)
    tgt = ref.target["column"]
    saved = an.lexical.match; an.lexical.match = lambda c: None
    # kolon adının kendisi ifadeler arasında olmasın: o kolonla birebir aynı anahtarlı ifadeleri gömme matrisinden çıkar
    key = TextHelper.key
    import numpy as np
    keys = {key(c) for c in df.columns}
    emb = an.embedding; keep = np.array([key(p) not in keys for c in an.ontology.concepts.values() for p in an.ontology.phrases(c)])
    o_owner, o_emb = emb._owner, emb._emb; emb._owner, emb._emb = o_owner[keep], o_emb[keep]
    man, _ = an.analyze(df, "x", target=tgt, use_llm=False)
    an.lexical.match = saved; emb._owner, emb._emb = o_owner, o_emb
    rows = [(r.name, r.concept, m.concept, r.role, m.role, m.confidence) for r, m in zip(ref.columns, man.columns) if r.role != "target"]
    ok_c = sum(a == b for _, a, b, *_ in rows); none = sum(b is None for _, _, b, *_ in rows); wrong = [(n, a, b) for n, a, b, *_ in rows if b not in (a, None)]
    ok_r = sum(a == b for *_, a, b, _ in rows)
    print(f"\n{path}: kavram doğru {ok_c}/{len(rows)} · kararsız(None→LLM) {none} · YANLIŞ {len(wrong)} · rol aynı {ok_r}/{len(rows)}")
    for w in wrong: print("   yanlış:", w)
    print("   kararsız:", [n for n, a, b, *_ in rows if b is None and a is not None])
