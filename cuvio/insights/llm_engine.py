"""
InsightEngine – teknik çıktıları iş diline çeviren LLM katmanı.
Anahtar yoksa / hata olursa şablon özet; 1 saat önbellek; refusal fallback.
"""
from __future__ import annotations

import hashlib
import json
import os
import time
from pathlib import Path

try:
    import anthropic
except ImportError:
    anthropic = None

from .prompts import HEADERS, SCOPE_TASK, SYSTEM


class InsightEngine:
    MODEL = os.getenv("CUVIO_LLM_MODEL", "claude-opus-5-5")
    CACHE_TTL = 3600

    def __init__(self, env_file: Path | str | None = None) -> None:
        self._load_env(env_file)
        self.api_key = os.getenv("ANTHROPIC_API_KEY")
        self.client = anthropic.Anthropic() if (anthropic and self.api_key) else None
        self._cache: dict[str, tuple[float, dict]] = {}
        self.last_error: str | None = None

    @staticmethod
    def _load_env(env_file: Path | str | None) -> None:
        p = Path(env_file) if env_file else Path.cwd() / ".env"
        if p.exists():
            for line in p.read_text(encoding="utf-8").splitlines():
                if "=" in line and not line.strip().startswith("#"):
                    k, v = line.split("=", 1); os.environ.setdefault(k.strip(), v.strip())

    @property
    def available(self) -> bool:
        return self.client is not None

    def status(self) -> dict:
        if not self.client:
            return {"configured": False, "state": "template", "detail": "no ANTHROPIC_API_KEY (template mode)"}
        if self.last_error:
            return {"configured": True, "state": "error", "detail": self.last_error}
        return {"configured": True, "state": "ready", "detail": self.MODEL}

    # ── ana giriş ──────────────────────────────────────────────────────────
    def generate(self, scope: str, context: dict, language: str = "en") -> dict:
        if scope not in SCOPE_TASK:
            raise ValueError(f"unknown scope: {scope}")
        key = hashlib.sha256(json.dumps([scope, language, context], sort_keys=True, default=str).encode()).hexdigest()
        hit = self._cache.get(key)
        if hit and time.time() - hit[0] < self.CACHE_TTL:
            return {**hit[1], "cached": True}
        result = self._call(scope, context, language) if self.available else None
        if result is None:
            result = self._template(scope, context, language)
        result["cached"] = False
        self._cache[key] = (time.time(), result)
        return result

    # ── Claude ─────────────────────────────────────────────────────────────
    def _call(self, scope: str, context: dict, language: str) -> dict | None:
        user = f"Language: {language}\nTask: {SCOPE_TASK[scope]}\n\nContext (JSON):\n{json.dumps(context, indent=1, default=str)}"
        try:
            try:
                resp = self.client.beta.messages.create(
                    model=self.MODEL, max_tokens=2000, system=SYSTEM, output_config={"effort": "low"},
                    betas=["server-side-fallback-2026-07-01"], fallbacks="default",
                    messages=[{"role": "user", "content": user}])
            except TypeError:
                resp = self.client.messages.create(model=self.MODEL, max_tokens=2000, system=SYSTEM,
                                                   output_config={"effort": "low"}, messages=[{"role": "user", "content": user}])
        except anthropic.AuthenticationError:
            self.last_error = "auth: invalid API key"; return None
        except anthropic.RateLimitError:
            self.last_error = "rate limit"; return None
        except anthropic.APIStatusError as e:
            msg = e.message
            try: msg = e.body["error"]["message"]
            except (TypeError, KeyError): pass
            self.last_error = self._short(f"api {e.status_code}: {msg}"); return None
        except anthropic.APIConnectionError as e:
            self.last_error = self._short(f"connection: {e}"); return None
        if resp.stop_reason == "refusal":
            self.last_error = "refusal"; return None
        text = "".join(b.text for b in resp.content if b.type == "text").strip()
        if not text:
            self.last_error = "empty response"; return None
        self.last_error = None
        return {"source": "claude", "model": resp.model, "text": text, "sections": self._sections(text),
                "usage": {"input_tokens": resp.usage.input_tokens, "output_tokens": resp.usage.output_tokens}}

    # ── şablon ─────────────────────────────────────────────────────────────
    def _template(self, scope: str, ctx: dict, language: str) -> dict:
        h = HEADERS["tr" if language == "tr" else "en"]
        tr = language == "tr"
        L = []
        if scope == "executive":
            k = ctx.get("kpis", {})
            L += [f"## {h[0]}", f"- {k.get('total_customers')} {'müşteri skorlandı' if tr else 'customers scored'}; "
                               f"{k.get('high_risk')} {'yüksek risk' if tr else 'high risk'} ({k.get('high_risk_share', '')}).",
                  f"## {h[1]}", "- " + ", ".join(d["display"] for d in ctx.get("global_drivers", [])[:3]),
                  f"## {h[2]}"] + [f"- {a['segment']} / {a['risk_level']}: {a['action']} ({a['customers']})" for a in ctx.get("top_actions", [])[:3]]
        elif scope == "customer":
            p = ctx.get("churn_prob"); p = f"{p:.0%}" if isinstance(p, (int, float)) else p
            L += [f"## {h[0]}", f"- {'Churn olasılığı' if tr else 'Churn probability'} {p}, {'risk' if tr else 'risk level'} {ctx.get('risk_level')}.",
                  f"## {h[1]}"] + [f"- {d['display']}: {'+' if d['shap'] > 0 else ''}{round(d['shap'] * 100, 1)} {'puan' if tr else 'points'}" for d in ctx.get("shap_top", [])[:3]] + \
                 [f"## {h[2]}", f"- {ctx.get('recommendation', {}).get('action', '')}"]
        else:
            s = ctx.get("profile", {})
            L += [f"## {h[0]}", f"- {s.get('customers')} {'müşteri, churn oranı' if tr else 'customers, churn rate'} {s.get('churn_rate')}.",
                  f"## {h[1]}", "- " + ", ".join(d["display"] for d in ctx.get("segment_drivers", [])[:3]),
                  f"## {h[2]}", f"- {ctx.get('action', '')}"]
        why = f" ({self.last_error})" if self.last_error else (" (API anahtarı yok)" if tr else " (no API key)")
        L += [f"## {h[3]}", ("- Şablon özet: LLM kullanılamadı" if tr else "- Template summary: LLM unavailable") + why +
              (". Maliyet/uplift değerleri varsayımdır." if tr else ". Costs/uplifts are assumptions.")]
        text = "\n".join(L)
        return {"source": "template", "model": None, "text": text, "sections": self._sections(text), "usage": None}

    @staticmethod
    def _sections(text: str) -> dict:
        out, cur = {}, None
        for line in text.splitlines():
            if line.startswith("## "):
                cur = line[3:].strip(); out[cur] = []
            elif cur is not None:
                out[cur].append(line)
        return {k: "\n".join(v).strip() for k, v in out.items()}

    @staticmethod
    def _short(e: str) -> str:
        return e if len(e) <= 110 else e[:107] + "..."
