"""Claude API calls with an on-disk cache (key = SHA-256 of the call) and a cost brake.

Every call is stored as cache/<kind>/<key[:2]>/<key>.json with the full request, the replicate
number, the response (text blocks, stop reason, usage) and its cost. `verify` and every rerun
read from there, so evaluation and checks need no API access. The brake sums the cost of all
stored calls and refuses a new call if the worst case of that call would exceed budget.max_usd.
"""

from __future__ import annotations

import hashlib
import json
import os
import threading
import time
from datetime import datetime, timezone
from pathlib import Path


class CacheMiss(RuntimeError):
    pass


class BudgetExceeded(RuntimeError):
    pass


def canonical(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def call_key(kind: str, request: dict, replicate: int = 0) -> tuple[str, dict]:
    material = {"kind": kind, "replicate": replicate, "request": request}
    return hashlib.sha256(canonical(material).encode("utf-8")).hexdigest(), material


def cost_usd(prices: dict, model: str, usage: dict) -> float:
    p = prices[model]
    return ((usage.get("input_tokens") or 0) * p["input"]
            + (usage.get("output_tokens") or 0) * p["output"]
            + (usage.get("cache_creation_input_tokens") or 0) * p["cache_write_5m"]
            + (usage.get("cache_read_input_tokens") or 0) * p["cache_read"]) / 1e6


def response_text(rec: dict) -> str:
    return "".join(b.get("text", "") for b in rec["response"]["content"] if b["type"] == "text").strip()


def thinking_param(spec: dict) -> dict:
    return {"type": spec["thinking"]}


def _response_dict(resp) -> dict:
    content = []
    for b in resp.content:
        if b.type == "text":
            content.append({"type": "text", "text": b.text})
        else:  # thinking text is omitted by these models; signatures are not kept
            content.append({"type": b.type})
    usage = resp.usage.model_dump(exclude_none=True) if hasattr(resp.usage, "model_dump") else dict(resp.usage)
    details = getattr(resp, "stop_details", None)
    if details is not None and hasattr(details, "model_dump"):
        details = details.model_dump(exclude_none=True)
    return {"id": resp.id, "model": resp.model, "stop_reason": resp.stop_reason, "stop_details": details,
            "content": content, "usage": usage}


def iter_cache(cache_dir: Path):
    if not cache_dir.exists():
        return
    for path in sorted(cache_dir.glob("*/*/*.json")):
        yield path, json.loads(path.read_text(encoding="utf-8"))


class LLM:
    def __init__(self, cfg: dict, offline: bool = False, log=print):
        self.cache_dir = Path(cfg["api"]["cache_dir"])
        self.prices = cfg["prices_usd_per_mtok"]
        self.max_usd = float(cfg["budget"]["max_usd"])
        self.api = cfg["api"]
        self.offline = offline
        self.log = log
        self.lock = threading.Lock()
        self.used: dict[str, str] = {}      # key -> kind, for every call this run touched
        self.new_calls = 0
        self.new_cost = 0.0
        self.reserved = 0.0
        self.spent = sum(rec.get("cost_usd", 0.0) for _, rec in iter_cache(self.cache_dir))
        self._client = None

    def path(self, kind: str, key: str) -> Path:
        return self.cache_dir / kind / key[:2] / f"{key}.json"

    def client(self):
        if self._client is None:
            import anthropic
            if not os.environ.get("ANTHROPIC_API_KEY"):
                raise RuntimeError("ANTHROPIC_API_KEY is not set")
            self._client = anthropic.Anthropic(max_retries=int(self.api["max_retries"]),
                                               timeout=float(self.api["timeout_s"]))
        return self._client

    def _worst_case(self, request: dict) -> float:
        p = self.prices[request["model"]]
        est_input = len(canonical(request)) / 2       # conservative: about 2 characters per token
        return (est_input * p["input"] + int(request["max_tokens"]) * p["output"]) / 1e6

    def call(self, kind: str, request: dict, replicate: int = 0) -> dict:
        key, material = call_key(kind, request, replicate)
        path = self.path(kind, key)
        if path.exists():
            rec = json.loads(path.read_text(encoding="utf-8"))
            with self.lock:
                self.used[key] = kind
            return rec
        if self.offline:
            raise CacheMiss(f"{kind} call {key[:12]} is not in {self.cache_dir}/")
        worst = self._worst_case(request)
        with self.lock:
            if self.spent + self.reserved + worst > self.max_usd:
                raise BudgetExceeded(f"cost brake: spent {self.spent:.4f} USD, reserved {self.reserved:.4f}, "
                                     f"next call up to {worst:.4f}, limit {self.max_usd:.2f}")
            self.reserved += worst
        try:
            t0 = time.perf_counter()
            resp = self.client().messages.create(**request)
            seconds = time.perf_counter() - t0
        finally:
            with self.lock:
                self.reserved -= worst
        response = _response_dict(resp)
        rec = {
            "key": key,
            "material": material,
            "response": response,
            "cost_usd": cost_usd(self.prices, request["model"], response["usage"]),
            "seconds": round(seconds, 3),
            "created_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        }
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(rec, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8",
                       newline="\n")
        os.replace(tmp, path)
        with self.lock:
            self.spent += rec["cost_usd"]
            self.new_cost += rec["cost_usd"]
            self.new_calls += 1
            self.used[key] = kind
        return rec
