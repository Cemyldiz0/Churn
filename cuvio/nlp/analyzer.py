"""
ColumnAnalyzer – yüklenen tablodan TASLAK manifest üretir.

Akış:  profil → hedef seçimi → kural katmanı (yapısal ipuçları) → sözlük + embedding ile kavram →
       istatistiksel sızıntı ve kopya kontrolü (NLP'den bağımsız) → belirsiz kolonlar için LLM → manifest

Her kolon kararı rol + kavram + güven + kaynak + gerekçe taşır. Karar veremediği yerde düşük güven verir;
son söz Kolon İnceleme ekranında kullanıcıdadır.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

import pandas as pd

from ..core.config import Settings
from ..core.constants import ColumnRoles, ColumnWarnings, ConceptKinds, Concepts, Sources, Words
from ..core.helpers import StatsHelper, TextHelper
from ..schemas import ColumnSpec, Manifest, Ontology
from .layers import EmbeddingMatcher, LexicalMatcher, LLMResolver, Match
from .profile import ColumnProfiler

R, S = ColumnRoles, Sources


@dataclass
class Decision:
    role: str
    confidence: float
    source: str
    reason: str
    extra: dict = field(default_factory=dict)


class ColumnAnalyzer:
    _SCORE_NAME = re.compile(Words.SCORE_NAME)
    _ID_NAME = re.compile(Words.ID_NAME)
    TARGET_CANDIDATES = 40           # hedef seçimi için LLM'e sorulan en çok ikili kolon

    def __init__(self, ontology: Ontology | None = None, use_embedding: bool = True, settings: Settings | None = None) -> None:
        """Bütün eşikler (embedding kabul, sızıntı AUC'si, kategori sınırları) settings'ten gelir."""
        self.settings = settings or Settings.load()
        self.ontology = ontology or Ontology()
        self.lexical = LexicalMatcher(self.ontology, self.settings)
        self.embedding = EmbeddingMatcher(self.ontology, self.settings) if use_embedding else None
        self.llm = LLMResolver(self.ontology)
        self.profiler = ColumnProfiler(self.settings)

    def layer_status(self) -> dict:
        return {"rule": True, "embedding": bool(self.embedding and self.embedding.available),
                "llm": self.llm.available, "llm_error": self.llm.last_error}

    # ── ana giriş ──────────────────────────────────────────────────────────
    def analyze(self, df: pd.DataFrame, dataset_id: str, target: str | None = None, use_llm: bool = True,
                language: str = "tr") -> tuple[Manifest, dict]:
        cols = [str(c) for c in df.columns]
        df = df.set_axis(cols, axis=1)
        prof0 = {p["name"]: p for p in self.profiler.run(df)["column_profiles"]}
        matches = self._match(cols, prof0)
        notes: list[str] = []

        target, target_src = self._pick_target(df, target, prof0, matches, use_llm, notes)
        vals = df[target].dropna().unique().tolist()
        positive = 1 if set(vals) <= {0, 1} else TextHelper.positive_value(vals)
        if positive not in vals:
            positive = df[target].value_counts().idxmin()
        positive = self.profiler.to_python(positive)
        profile = self.profiler.run(df, target, positive)
        profs = {p["name"]: p for p in profile["column_profiles"]}

        specs: dict[str, ColumnSpec] = {target: ColumnSpec(
            name=target, role=R.TARGET, dtype=profs[target]["dtype"], concept=Concepts.CHURN_LABEL, label="Churn", use_in_model=False,
            confidence=1.0 if target_src == S.USER else 0.9, source=target_src, n_unique=profs[target]["n_unique"],
            reason=f"hedef kolon; pozitif sınıf = {positive!r} (oran %{profile['positive_rate'] * 100:.1f})")}
        uncertain: list[str] = []
        for c in cols:
            if c == target:
                continue
            d, concept = self._decide(profs[c], matches.get(c))
            cdef = self.ontology.get(concept)
            m = matches.get(c)
            conf = d.confidence if (concept is None or m.source == S.RULE) else min(d.confidence, max(m.score, 0.5))
            src = d.source if d.source == S.STATS or concept is None or m.source == S.RULE else S.EMBEDDING
            specs[c] = ColumnSpec(
                name=c, role=d.role, dtype=profs[c]["dtype"], concept=concept, confidence=round(conf, 2), source=src, reason=d.reason,
                use_in_model=d.role in ColumnRoles.MODEL and not (cdef and cdef.action), n_unique=profs[c]["n_unique"],
                derived=bool(cdef and cdef.derived and d.role in ColumnRoles.MODEL), **d.extra)
            if cdef and cdef.action and d.role in ColumnRoles.MODEL:
                specs[c].reason += "; aksiyon kolonu (öneri motoru çıktısı) – modele girmez, raporlamada kullanılır"
            gray = m is not None and concept is None and m.score >= self.settings.embedding_gray
            if d.role not in (R.LEAKAGE, R.DATE) and (d.confidence < self.settings.low_confidence or gray or (concept is None and d.role in ColumnRoles.MODEL)):
                uncertain.append(c)

        self._redundancy(df, specs, target)
        llm_info = self._llm_pass(specs, profs, uncertain, cols, language) if use_llm else None
        self._labels(specs)

        man = Manifest(dataset_id=dataset_id, target={"column": target, "positive": positive},
                       columns=[specs[c] for c in cols], notes=notes).normalize()
        report = {"profile": profile, "layers": self.layer_status(), "llm": llm_info,
                  "sources": pd.Series([s.source for s in man.columns]).value_counts().to_dict(),
                  "low_confidence": [s.name for s in man.columns if s.confidence < self.settings.low_confidence]}
        return man, report

    # ── kavram eşleştirme ──────────────────────────────────────────────────
    def _match(self, cols: list[str], profs: dict) -> dict[str, Match]:
        out = {c: m for c in cols if (m := self.lexical.match(c))}
        rest = [c for c in cols if c not in out]
        if self.embedding and self.embedding.available and rest:
            ex = {c: profs[c]["examples"] for c in rest if profs[c]["dtype"] == "object" and not profs[c]["hints"].get("numeric_text")
                  and profs[c]["n_unique"] <= self.settings.categorical_max_unique}
            out.update(self.embedding.match_many(rest, ex))
        return out

    def _accepted(self, m: Match | None) -> bool:
        # Ölçüm (scripts/eval_embedding_only.py): yanlış eşleşmelerin neredeyse tamamında ilk iki aday arasındaki fark
        # embedding_margin'in (0.04) altında. Skor ne kadar yüksek olursa olsun fark küçükse karar verilmez, kolon LLM'e/kullanıcıya kalır.
        st = self.settings
        return bool(m and (m.source == S.RULE or (m.score >= st.embedding_accept and m.margin >= st.embedding_margin)))

    # ── hedef ──────────────────────────────────────────────────────────────
    def _pick_target(self, df, target, profs, matches, use_llm, notes) -> tuple[str, str]:
        if target:
            if target not in df.columns:
                raise ValueError(f"hedef kolon yok: {target}")
            if df[target].nunique() != 2:
                raise ValueError(f"hedef kolon ikili olmalı ({df[target].nunique()} farklı değer var)")
            return target, S.USER
        binary = [c for c, p in profs.items() if p["n_unique"] == 2]
        hits = sorted((c for c in binary if (m := matches.get(c)) and m.concept == Concepts.CHURN_LABEL and self._accepted(m)),
                      key=lambda c: -matches[c].score)
        if hits:
            return hits[0], matches[hits[0]].source
        if use_llm and self.llm.available and binary:
            res = self.llm.resolve([self.llm.card(profs[c]) for c in binary[: self.TARGET_CANDIDATES]], {}, list(profs), want_target=True)
            if res and res["target_column"] in binary:
                notes.append(f"hedef kolon LLM tarafından seçildi: {res['target_column']}")
                return res["target_column"], S.LLM
        raise ValueError("This file has no churn (left / stayed) column, which is needed to train a model. "
                         "To get predictions for a customer list, upload it on the 'Score a list' page instead. "
                         f"If one of these two-valued columns is the churn column, pick it as the target: {binary[:15]}")

    # ── kural katmanı ──────────────────────────────────────────────────────
    def _decide(self, p: dict, m: Match | None) -> tuple[Decision, str | None]:
        st, h, name, nun = self.settings, p["hints"], p["name"], p["n_unique"]
        concept = m.concept if self._accepted(m) else None
        if concept == Concepts.CHURN_LABEL:
            concept = None                       # hedef zaten seçildi; ikinci bir "churn" kolonu kavramsız kalır
        kind = self.ontology.get(concept).kind if concept else None
        auc = p.get("signal", {}).get("auc")
        k = TextHelper.key(name)
        extra: dict = {}

        if h.get("constant"):
            return Decision(R.IGNORE, 1.0, S.RULE, "tek değer içeriyor; bilgi taşımıyor"), None

        score_like = bool(self._SCORE_NAME.match(k)) or (m is not None and m.concept == Concepts.CHURN_PROBABILITY and m.score >= st.embedding_gray)
        if auc is not None and auc >= st.leak_auc and (h.get("probability_like") or score_like):
            return Decision(R.LEAKAGE, 0.99, S.STATS, f"tek başına AUC {auc:.3f}; hazır tahmin/olasılık kolonu görünümünde"), Concepts.CHURN_PROBABILITY
        if auc is not None and auc >= st.leak_auc_hard:
            return Decision(R.LEAKAGE, 0.95, S.STATS, f"tek başına AUC {auc:.3f}; hedefi birebir veriyor"), None
        if score_like and h.get("probability_like"):
            return Decision(R.LEAKAGE, 0.85, S.RULE, "ad ve değer aralığı hazır bir olasılık/skor kolonuna işaret ediyor"), Concepts.CHURN_PROBABILITY
        if concept == Concepts.CHURN_PROBABILITY:
            concept = None
        if auc is not None and auc >= st.leak_auc:
            extra["warnings"] = [ColumnWarnings.SUSPECTED_LEAKAGE]
        warn = f"; UYARI: tek başına AUC {auc:.3f} – hedefi neredeyse belirliyor, bu kolon olmadan da model eğitilir" if "warnings" in extra else ""

        if h.get("date_like"):
            return Decision(R.DATE, 0.98, S.RULE, "tarih olarak ayrıştırılabiliyor"), concept if kind == ConceptKinds.DATE else None
        is_float = p["dtype"] == "float"
        if h.get("id_candidate"):
            return Decision(R.ID, 0.95, S.RULE, f"neredeyse her satırda farklı ({p['unique_ratio']:.0%} benzersiz)"), Concepts.CUSTOMER_ID
        if not is_float and nun > st.id_min_unique and ((concept == Concepts.CUSTOMER_ID and p["unique_ratio"] > 0.3)
                                                         or (self._ID_NAME.search(k) and p["unique_ratio"] > 0.5)):
            return Decision(R.ID, 0.9, S.RULE, f"kimlik kolonu ({p['unique_ratio']:.0%} benzersiz); anahtar olarak güvenilirliği eğitimde kontrol edilir"), Concepts.CUSTOMER_ID
        if concept == Concepts.CUSTOMER_ID:
            concept = None
        if h.get("long_text"):
            return Decision(R.TEXT, 0.9, S.RULE, "serbest metin"), concept

        if nun == 2:
            if p["dtype"] == "object":
                extra["positive_value"] = str(h.get("positive_value"))
            extra["standardized"] = bool(h.get("equally_spaced"))
            why = "iki değerli" + (" (z-score'lanmış; 0/1'e çevrilir)" if extra["standardized"] else "")
            return Decision(R.BINARY, 0.97, S.RULE, why + warn, extra), concept
        if h.get("equally_spaced"):
            extra["standardized"] = True
            return Decision(R.ORDINAL, 0.93, S.RULE, f"eşit aralıklı {nun} seviye: z-score'lanmış sayım/sıralı ölçek; seviye numarasına çevrilir" + warn, extra), concept

        if p["dtype"] == "object":
            if h.get("numeric_text"):
                extra["as_number"] = True
                return Decision(R.NUMERIC, 0.9, S.RULE, "metin olarak saklanmış sayı; sayıya çevrilir" + warn, extra), concept
            if nun <= st.categorical_max_unique:
                if h.get("shorten_sep"):
                    extra["shorten_sep"] = h["shorten_sep"]
                return Decision(R.CATEGORICAL, 0.95, S.RULE, f"{nun} kategorili metin" + warn, extra), concept
            if p["unique_ratio"] > 0.5:
                return Decision(R.IGNORE, 0.6, S.RULE, f"çok fazla benzersiz metin değeri ({nun}); kimlik ya da serbest metin olabilir"), concept
            extra["warnings"] = extra.get("warnings", []) + [ColumnWarnings.HIGH_CARDINALITY]
            return Decision(R.CATEGORICAL, 0.75, S.RULE, f"çok kategorili ({nun}); en sık 40 kategori ayrı, kalanı 'diğer' olarak modele girer", extra), concept

        extra["standardized"] = bool(h.get("zscore_like"))
        if h.get("small_int"):
            # az değerli tamsayı: sayım mı, sıralı seviye mi, etiket kodu mu? Yapıdan anlaşılmaz; kavramın doğal tipi belirler
            if kind == ConceptKinds.NOMINAL:
                return Decision(R.CATEGORICAL, 0.85, S.RULE, f"{nun} değerli tamsayı kod; kavramı ({concept}) kategorik" + warn, extra), concept
            if kind in (ConceptKinds.COUNT, ConceptKinds.NUMERIC):
                return Decision(R.NUMERIC, 0.88, S.RULE, f"{nun} değerli sayım" + warn, extra), concept
            if kind == ConceptKinds.ORDINAL:
                return Decision(R.ORDINAL, 0.85, S.RULE, f"{nun} seviyeli sıralı ölçek" + warn, extra), concept
            return Decision(R.ORDINAL, 0.55, S.RULE, f"{nun} değerli tamsayı; sayım mı, seviye mi, kod mu belirsiz" + warn, extra), concept
        z = " (z-score'lanmış görünüyor)" if extra["standardized"] else ""
        return Decision(R.NUMERIC, 0.95, S.RULE, "sürekli sayısal" + z + warn, extra), concept

    # ── kopya / türev kolonlar (istatistiksel, NLP'den bağımsız) ───────────
    def _redundancy(self, df: pd.DataFrame, specs: dict[str, ColumnSpec], target: str) -> None:
        usable = [c for c, s in specs.items() if s.role in R.TABULAR and s.use_in_model or
                  (s.role in R.DISCRETE and c != target)]
        fd = StatsHelper.functional_dependencies(df[usable], max_unique=self.settings.categorical_max_unique)
        nun = df[usable].nunique()
        order = {c: i for i, c in enumerate(df.columns)}

        def drop(c: str, of: str, why: str) -> None:
            s = specs[c]
            s.role, s.use_in_model, s.duplicate_of, s.source, s.confidence, s.derived = R.IGNORE, False, of, S.STATS, 0.95, False
            s.reason, s.warnings = why, sorted(set(s.warnings) | {ColumnWarnings.REDUNDANT})

        for b in sorted(fd, key=lambda c: (nun[c], order[c])):
            if specs[b].role == R.IGNORE:
                continue
            twins = [a for a in fd[b] if b in fd.get(a, []) and specs[a].role != R.IGNORE]
            finer = [a for a in fd[b] if a not in twins and specs[a].role != R.IGNORE]
            for a in twins:
                if order[a] < order[b] and specs[b].duplicate_of is None:
                    same = df[a].astype(str).equals(df[b].astype(str))
                    if same:
                        drop(b, a, f"'{a}' kolonunun birebir kopyası")
                    else:
                        specs[b].duplicate_of = a
                        specs[b].warnings = sorted(set(specs[b].warnings) | {ColumnWarnings.ONE_TO_ONE})
                        specs[b].reason += f"; NOT: '{a}' ile birebir eşleşiyor (her değerin tek karşılığı var)"
            if specs[b].role == R.IGNORE or not finer:
                continue
            keep = [a for a in finer if nun[a] <= self.settings.one_hot_budget]
            if keep:       # daha ayrıntılı ama hâlâ az kategorili bir kolon varken kaba kopyaya gerek yok
                a = max(keep, key=lambda c: nun[c])
                drop(b, a, f"'{a}' kolonundan birebir türetilebiliyor ({nun[b]} değer ← {nun[a]} değer); kabalaştırılmış kopya")
            else:          # belirleyiciler çok kategorili alt kırılımlar: kaba olan yeterli
                for a in finer:
                    if specs[a].role == R.CATEGORICAL:
                        drop(a, b, f"'{b}' kolonunun alt kırılımı ({nun[a]} değer, her biri tek bir {b} değerine bağlı); '{b}' yeterli")

    # ── LLM katmanı ────────────────────────────────────────────────────────
    def _llm_pass(self, specs, profs, uncertain, cols, language) -> dict | None:
        st = self.settings
        todo = [c for c in uncertain if specs[c].role != R.IGNORE or specs[c].source == S.RULE][: st.llm_max_columns]
        if not todo or not self.llm.available:
            return {"called": False, "reason": "belirsiz kolon yok" if not todo else "LLM yapılandırılmamış (ANTHROPIC_API_KEY yok)", "candidates": todo}
        cards = [self.llm.card(profs[c], id_like=specs[c].role == R.ID) for c in todo]
        guesses = {c: {"role": specs[c].role, "concept": specs[c].concept, "confidence": specs[c].confidence} for c in todo}
        res = self.llm.resolve(cards, guesses, cols, language=language)
        if res is None:
            return {"called": True, "error": self.llm.last_error, "candidates": todo}
        changed = []
        for c, r in res["columns"].items():
            if c not in todo:
                continue
            s, p = specs[c], profs[c]
            conf = float(min(max(r.get("confidence", 0.7), 0.5), 0.95))
            touched = False
            allowed = {R.CATEGORICAL, R.ORDINAL, R.NUMERIC, R.IGNORE, R.TEXT, R.ID} | ({R.BINARY} if p["n_unique"] == 2 else set())
            role = r["role"]
            if role in (R.CATEGORICAL, R.ORDINAL) and p["n_unique"] > st.categorical_max_unique and p["dtype"] != "object":
                role = s.role                       # çok değerli sayısal kolon etiket olamaz
            if role == R.NUMERIC and p["dtype"] == "object" and not p["hints"].get("numeric_text"):
                role = s.role
            if role != s.role and role in allowed and s.confidence < st.low_confidence:
                s.role, touched = role, True
            if r.get("concept") and r["concept"] not in Concepts.RESERVED and r["concept"] != s.concept \
                    and conf >= st.llm_min_concept_confidence and (s.concept is None or s.confidence < st.low_confidence):
                s.concept, touched = r["concept"], True
                cd = self.ontology.get(s.concept)
                s.derived = bool(cd and cd.derived and s.role in ColumnRoles.MODEL)
            if touched or s.confidence < st.low_confidence:
                s.confidence, s.source = round(max(conf, s.confidence) if not touched else conf, 2), S.LLM
                s.reason = (r.get("reason") or s.reason)[:300]
                s.use_in_model = s.role in ColumnRoles.MODEL and ColumnWarnings.REDUNDANT not in s.warnings
                changed.append(c)
        return {"called": True, "model": res["model"], "usage": res["usage"], "candidates": todo, "changed": changed}

    # ── etiketler ──────────────────────────────────────────────────────────
    def _labels(self, specs: dict[str, ColumnSpec]) -> None:
        best: dict[str, ColumnSpec] = {}
        for s in specs.values():
            # aynı kavram birden çok kolondaysa etiketi en güvenilir, eşitlikte en kısa adlı kolon alır (clv_score > original_clv_score)
            if s.concept and s.role not in (R.IGNORE, R.LEAKAGE) and (s.concept not in best or
                    (s.confidence, -len(s.name)) > (best[s.concept].confidence, -len(best[s.concept].name))):
                best[s.concept] = s
        for s in specs.values():
            if s.role == R.TARGET:
                continue
            cd = self.ontology.get(s.concept)
            s.label = cd.en if (cd and best.get(s.concept) is s) else (TextHelper.words(s.name).capitalize() or s.name)
