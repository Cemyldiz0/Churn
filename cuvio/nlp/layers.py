"""
NLP katmanları – kolon adını (ve örnek değerleri) ontolojideki kavramlarla eşleştirir.

  1. LexicalMatcher  (kural)     : normalize edilmiş ad bir eş anlamlıyla birebir aynıysa -> kesin eşleşme
  2. EmbeddingMatcher            : çok dilli sentence-transformer ile anlamsal benzerlik (TR ↔ EN)
  3. LLMResolver                 : belirsiz kalan kolonlar için Claude; yapılandırılmış (JSON şema) çıktı

Hepsi aynı şeyi döndürür: kavram + güven (0-1) + kaynak. Gizlilik: LLM'e ham satır gitmez; yalnızca
kolon adı, tip özeti ve MASKELENMİŞ birkaç örnek değer gider (mask_value).
"""
from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from ..core.helpers import JsonIO
from .profile import fold, key, words

EMBEDDING_MODEL = os.getenv("CUVIO_EMBEDDING_MODEL", "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2")


@dataclass
class Concept:
    id: str
    family: str
    kind: str
    en: str
    tr: str
    description: str
    synonyms: list[str]
    derived: bool = False
    pipeline: bool = False
    action: bool = False


class Ontology:
    def __init__(self, path: Path | str | None = None) -> None:
        blob = JsonIO.read(path or Path(__file__).with_name("ontology.json"))
        self.families: dict[str, str] = blob["families"]
        self.concepts: dict[str, Concept] = {c["id"]: Concept(**c) for c in blob["concepts"]}

    def ids(self) -> list[str]:
        return list(self.concepts)

    def get(self, cid: str | None) -> Concept | None:
        return self.concepts.get(cid) if cid else None

    def phrases(self, c: Concept) -> list[str]:
        """Bir kavramı temsil eden tüm ifadeler (TR ifadelerin ASCII'ye indirgenmiş hali dahil)."""
        base = [c.en, c.tr, *c.synonyms]
        out = {p.lower() for p in base} | {fold(p).lower() for p in base}
        return sorted(out)

    def to_public(self) -> dict:
        return {"families": self.families,
                "concepts": [{"id": c.id, "family": c.family, "kind": c.kind, "en": c.en, "tr": c.tr, "description": c.description,
                              "derived": c.derived, "pipeline": c.pipeline} for c in self.concepts.values()]}


@dataclass
class Match:
    concept: str | None
    score: float
    source: str
    runner_up: str | None = None
    margin: float = 0.0


# ── 1. sözlük eşleşmesi ────────────────────────────────────────────────────
class LexicalMatcher:
    def __init__(self, ontology: Ontology) -> None:
        self.index: dict[str, str] = {}
        for c in ontology.concepts.values():
            for p in ontology.phrases(c):
                self.index.setdefault(key(p), c.id)

    def match(self, column: str) -> Match | None:
        cid = self.index.get(key(column))
        return Match(cid, 0.97, "rule") if cid else None


# ── 2. embedding ───────────────────────────────────────────────────────────
class EmbeddingMatcher:
    """Kavram ifadeleri bir kez gömülür; kolon metni en yakın ifadeyle karşılaştırılır."""
    _model = None

    def __init__(self, ontology: Ontology) -> None:
        self.ontology = ontology
        self.available = self._load()
        if not self.available:
            return
        self._owner, texts = [], []
        for c in ontology.concepts.values():
            for p in ontology.phrases(c):
                self._owner.append(c.id); texts.append(p)
        self._owner = np.array(self._owner)
        self._emb = self._encode(texts)
        self._desc_ids = list(ontology.concepts)
        self._desc = self._encode([f"{c.en}: {c.description}" for c in ontology.concepts.values()])

    @classmethod
    def _load(cls) -> bool:
        if cls._model is None:
            try:
                import logging
                import warnings
                warnings.filterwarnings("ignore", module="huggingface_hub")
                logging.getLogger("sentence_transformers").setLevel(logging.ERROR)
                from sentence_transformers import SentenceTransformer
                cls._model = SentenceTransformer(EMBEDDING_MODEL)
            except Exception as e:                    # paket yok / model indirilemedi -> katman devre dışı
                cls._model = False
                cls.error = str(e)[:200]
        return bool(cls._model)

    def _encode(self, texts: list[str]) -> np.ndarray:
        return np.asarray(self._model.encode(texts, normalize_embeddings=True, show_progress_bar=False, batch_size=64))

    def match_many(self, columns: list[str], examples: dict[str, list] | None = None) -> dict[str, Match]:
        if not self.available or not columns:
            return {}
        names = self._encode([words(c) or c for c in columns])
        sims = names @ self._emb.T                                   # kolon × ifade
        ctx = None
        if examples:
            # kategorik kolonlarda örnek değerler de bağlam verir ("Tarife: Youth 15GB, Basic 5GB")
            ctx = self._encode([f"{words(c)}: {', '.join(str(v)[:30] for v in examples.get(c, [])[:4])}" for c in columns]) @ self._desc.T
        out = {}
        for i, c in enumerate(columns):
            best: dict[str, float] = {}
            for cid, s in zip(self._owner, sims[i]):
                if s > best.get(cid, -1): best[cid] = float(s)
            if ctx is not None and examples.get(c):
                for cid, s in zip(self._desc_ids, ctx[i]):
                    best[cid] = max(best[cid], float(s) - 0.08)       # açıklama eşleşmesi ad eşleşmesinden zayıf kanıt
            ranked = sorted(best.items(), key=lambda kv: -kv[1])
            out[c] = Match(ranked[0][0], round(ranked[0][1], 3), "embedding", ranked[1][0], round(ranked[0][1] - ranked[1][1], 3))
        return out


# ── gizlilik ───────────────────────────────────────────────────────────────
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")


def mask_value(v) -> str:
    """Örnek değeri LLM'e göndermeden önce maskeler: e-posta ve rakam dizileri gizlenir, uzun metin kesilir."""
    s = _EMAIL.sub("<email>", str(v))
    s = re.sub(r"\d{5,}", lambda m: "#" * len(m.group()), s)          # telefon / kimlik / kart benzeri uzun sayılar
    return s[:40]


def column_card(profile: dict, id_like: bool = False) -> dict:
    """LLM'e giden kolon özeti. Kimlik benzeri kolonlarda örnek değer hiç gönderilmez."""
    card = {"name": profile["name"], "dtype": profile["dtype"], "n_unique": profile["n_unique"],
            "hints": sorted(k for k, v in profile.get("hints", {}).items() if v is True)}
    if "numeric" in profile:
        card["range"] = [round(profile["numeric"]["min"], 3), round(profile["numeric"]["max"], 3)]
    if not id_like and profile["dtype"] == "object":
        card["examples"] = [mask_value(v) for v in profile.get("examples", [])[:4]]
    return card


# ── 3. LLM ─────────────────────────────────────────────────────────────────
class LLMResolver:
    MODEL = os.getenv("CUVIO_LLM_MODEL", "claude-opus-5-5")
    SYSTEM = (
        "You label the columns of a customer-churn dataset for an automated ML pipeline. "
        "Column names may be in Turkish or English, abbreviated, or cryptic. "
        "For each column choose the technical ROLE and, when one clearly fits, the business CONCEPT from the provided list "
        "(use null rather than forcing a poor fit). Base decisions on the name, type summary and masked example values only. "
        "Roles: target (the churn label), id (row/customer identifier), leakage (a precomputed prediction or post-outcome information), "
        "date, binary (two values), categorical (unordered labels, including integer codes for labels), "
        "ordinal (ordered levels), numeric (measured quantity or count), text (free text), ignore (constant or useless). "
        "Give a confidence between 0 and 1 and a one-sentence reason in the language requested.")

    def __init__(self, ontology: Ontology, env_file: Path | str | None = None) -> None:
        self.ontology = ontology
        self.last_error: str | None = None
        self.client = None
        try:
            import anthropic
            from ..insights.llm_engine import InsightEngine
            InsightEngine._load_env(env_file)
            if os.getenv("ANTHROPIC_API_KEY") and os.getenv("CUVIO_DISABLE_LLM") != "1":
                self.client = anthropic.Anthropic()
            self._anthropic = anthropic
        except ImportError:
            self._anthropic = None

    @property
    def available(self) -> bool:
        return self.client is not None

    def _schema(self, want_target: bool) -> dict:
        col = {"type": "object", "additionalProperties": False, "required": ["name", "role", "concept", "confidence", "reason"],
               "properties": {"name": {"type": "string"},
                              "role": {"type": "string", "enum": ["target", "id", "leakage", "date", "binary", "categorical", "ordinal", "numeric", "text", "ignore"]},
                              "concept": {"anyOf": [{"type": "string", "enum": self.ontology.ids()}, {"type": "null"}]},
                              "confidence": {"type": "number"}, "reason": {"type": "string"}}}
        props = {"columns": {"type": "array", "items": col}}
        if want_target:
            props["target_column"] = {"anyOf": [{"type": "string"}, {"type": "null"}]}
        return {"type": "object", "additionalProperties": False, "required": list(props), "properties": props}

    def resolve(self, cards: list[dict], guesses: dict[str, dict], all_columns: list[str], want_target: bool = False,
                language: str = "tr") -> dict | None:
        """cards: belirsiz kolonların özetleri. Dönen: {"columns": {ad: {...}}, "target_column": ...} veya None (LLM yok/hata)."""
        if not self.available or not (cards or want_target):
            return None
        concepts = "\n".join(f"- {c.id} [{c.kind}]: {c.description}" for c in self.ontology.concepts.values())
        user = (f"Reason language: {language}\n\nConcepts:\n{concepts}\n\n"
                f"All column names in the dataset (context only): {json.dumps(all_columns, ensure_ascii=False)}\n\n"
                f"Columns to label, with the pipeline's current guess:\n"
                + "\n".join(json.dumps({**c, "current_guess": guesses.get(c["name"], {})}, ensure_ascii=False) for c in cards)
                + ("\n\nAlso return target_column: the column that is the churn label, or null if none is." if want_target else ""))
        kw = dict(model=self.MODEL, max_tokens=16000, system=self.SYSTEM, messages=[{"role": "user", "content": user}],
                  output_config={"effort": "low", "format": {"type": "json_schema", "schema": self._schema(want_target)}})
        a = self._anthropic
        try:
            try:      # güvenlik sınıflandırıcısı reddederse sunucu tarafı yedek modele geçsin
                resp = self.client.beta.messages.create(betas=["server-side-fallback-2026-07-01"], fallbacks="default", **kw)
            except TypeError:
                resp = self.client.messages.create(**kw)
        except a.AuthenticationError:
            self.last_error = "auth: invalid API key"; return None
        except a.RateLimitError:
            self.last_error = "rate limit"; return None
        except a.APIStatusError as e:
            self.last_error = f"api {e.status_code}: {str(getattr(e, 'message', e))[:120]}"; return None
        except a.APIConnectionError as e:
            self.last_error = f"connection: {str(e)[:100]}"; return None
        if resp.stop_reason in ("refusal", "max_tokens"):
            self.last_error = resp.stop_reason; return None
        try:
            data = json.loads(next(b.text for b in resp.content if b.type == "text"))
        except (StopIteration, json.JSONDecodeError):
            self.last_error = "unparseable response"; return None
        self.last_error = None
        known = set(all_columns)
        return {"columns": {c["name"]: c for c in data.get("columns", []) if c.get("name") in known},
                "target_column": data.get("target_column") if data.get("target_column") in known else None,
                "model": resp.model, "usage": {"input_tokens": resp.usage.input_tokens, "output_tokens": resp.usage.output_tokens}}
