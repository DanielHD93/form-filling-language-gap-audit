"""Claude API calls with an on-disk cache (key = SHA-256 of the call) and a cost brake.

Every call is stored as cache/<kind>/<key[:2]>/<key>.json with the full request, the replicate
number, the response (text blocks, stop reason, usage) and its cost. `verify` and every rerun
read from there, so evaluation and checks need no API access. Calls go one by one or, with
api.mode = batch, as Message Batches at half price (custom_id = cache key). The brake sums the
cost of all stored calls and refuses a call or a whole batch if its estimate would take the total
over budget.max_usd. A single call is estimated at its worst case (every token up to max_tokens);
a batched call at budget.estimate_factor x the measured mean cost of that kind of call, at most
its worst case.
"""

from __future__ import annotations

import hashlib
import json
import os
import threading
import time
from datetime import datetime, timezone
from pathlib import Path


BATCH_DISCOUNT = 0.5    # Message Batches API: half price on all token types
NL = "\n"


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
        self.factor = float(cfg["budget"].get("estimate_factor", 0))
        self.spent = 0.0
        self._sum: dict[tuple[str, str], float] = {}   # (kind, model) -> summed cost at batch prices
        self._n: dict[tuple[str, str], int] = {}
        for _, rec in iter_cache(self.cache_dir):
            self.spent += rec.get("cost_usd", 0.0)
            self._count(rec)
        self.failures: list[dict] = []
        self._client = None

    def _count(self, rec: dict) -> None:
        k = (rec["material"]["kind"], rec["material"]["request"]["model"])
        batch_cost = rec["cost_usd"] if rec.get("batch_id") else rec["cost_usd"] * BATCH_DISCOUNT
        self._sum[k] = self._sum.get(k, 0.0) + batch_cost
        self._n[k] = self._n.get(k, 0) + 1

    def batch_estimate(self, kind: str, request: dict) -> float:
        """Brake estimate for one batched call: estimate_factor x the measured mean cost of this kind of call,
        at most the worst case (every token up to max_tokens); the worst case if nothing was measured yet."""
        worst = self._worst_case(request, batch=True)
        k = (kind, request["model"])
        if self.factor > 0 and self._n.get(k):
            return min(worst, self.factor * self._sum[k] / self._n[k])
        return worst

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

    def _worst_case(self, request: dict, batch: bool = False) -> float:
        p = self.prices[request["model"]]
        est_input = len(canonical(request)) / 2       # conservative: about 2 characters per token
        cost = (est_input * p["input"] + int(request["max_tokens"]) * p["output"]) / 1e6
        return cost * (BATCH_DISCOUNT if batch else 1.0)

    def _store(self, kind: str, key: str, material: dict, response: dict, seconds: float | None,
               batch_id: str | None = None) -> dict:
        cost = cost_usd(self.prices, material["request"]["model"], response["usage"])
        rec = {
            "key": key,
            "material": material,
            "response": response,
            "cost_usd": cost * (BATCH_DISCOUNT if batch_id else 1.0),
            "batch_id": batch_id,
            "seconds": None if seconds is None else round(seconds, 3),
            "created_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        }
        path = self.path(kind, key)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(rec, ensure_ascii=False, indent=1, sort_keys=True) + NL, encoding="utf-8",
                       newline=NL)
        os.replace(tmp, path)
        with self.lock:
            self.spent += rec["cost_usd"]
            self.new_cost += rec["cost_usd"]
            self.new_calls += 1
            self.used[key] = kind
            self._count(rec)
        return rec

    def cached(self, kind: str, request: dict, replicate: int = 0) -> dict | None:
        key, _ = call_key(kind, request, replicate)
        path = self.path(kind, key)
        if not path.exists():
            return None
        rec = json.loads(path.read_text(encoding="utf-8"))
        with self.lock:
            self.used[key] = kind
        return rec

    def call(self, kind: str, request: dict, replicate: int = 0) -> dict:
        rec = self.cached(kind, request, replicate)
        if rec is not None:
            return rec
        key, material = call_key(kind, request, replicate)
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
        return self._store(kind, key, material, _response_dict(resp), seconds)

    def run_many(self, calls: list[tuple[str, dict, int]], label: str) -> list[dict | None]:
        """Run (kind, request, replicate) calls: cached ones from disk, the rest as one Message Batch
        (api.mode = batch, half price) or one by one (api.mode = sync). Failed calls come back as None."""
        out: list[dict | None] = [self.cached(k, r, rep) for k, r, rep in calls]
        missing = [i for i, rec in enumerate(out) if rec is None]
        if not missing:
            return out
        if self.offline:
            k, r, rep = calls[missing[0]]
            raise CacheMiss(f"{len(missing)} {label} call(s) not in {self.cache_dir}/, "
                            f"e.g. {call_key(k, r, rep)[0][:12]}")
        if self.api.get("mode", "sync") == "batch":
            for i, rec in zip(missing, self._batch([calls[i] for i in missing], label)):
                out[i] = rec
            return out
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=int(self.api["concurrency"])) as pool:
            for i, rec in zip(missing, pool.map(lambda c: self.call(*c), [calls[i] for i in missing])):
                out[i] = rec
        return out

    def _open_batches(self) -> dict:
        path = self.cache_dir / "batches_open.json"
        return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}

    def _save_open(self, open_: dict) -> None:
        path = self.cache_dir / "batches_open.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        if not open_:
            path.unlink(missing_ok=True)
            return
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(open_, indent=1, sort_keys=True) + NL, encoding="utf-8", newline=NL)
        os.replace(tmp, path)

    def _wait_and_collect(self, client, batch_id: str, keyed: dict, results: dict, label: str, round_no: int,
                          n: int) -> list[str]:
        """Poll until the batch has ended, store every succeeded request, return the keys that failed."""
        t0, last = time.perf_counter(), None
        while True:
            batch = client.messages.batches.retrieve(batch_id)
            counts = batch.request_counts
            state = (batch.processing_status, counts.processing, counts.succeeded, counts.errored)
            if state != last:
                self.log(f"    {batch.processing_status}: {counts.succeeded} done, {counts.processing} running, "
                         f"{counts.errored} errored, {time.perf_counter() - t0:.0f} s")
                last = state
            if batch.processing_status == "ended":
                break
            time.sleep(float(self.api.get("batch_poll_s", 15)))
        failed = []
        for item in client.messages.batches.results(batch_id):
            kind, material = keyed[item.custom_id]
            if item.result.type == "succeeded":
                results[item.custom_id] = self._store(kind, item.custom_id, material,
                                                      _response_dict(item.result.message), None, batch_id)
            else:
                failed.append(item.custom_id)
                self.failures.append({"kind": kind, "key": item.custom_id, "type": item.result.type,
                                      "batch_id": batch_id})
        with open(self.cache_dir / "batches.jsonl", "a", encoding="utf-8", newline=NL) as f:
            f.write(json.dumps({"batch_id": batch_id, "label": label, "round": round_no, "requests": n,
                                "succeeded": n - len(failed), "failed": len(failed),
                                "seconds": round(time.perf_counter() - t0),
                                "ended_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}) + NL)
        return failed

    def _batch(self, calls: list[tuple[str, dict, int]], label: str) -> list[dict | None]:
        keyed = {}
        for kind, request, rep in calls:
            key, material = call_key(kind, request, rep)
            keyed[key] = (kind, material)
        results: dict[str, dict] = {}
        client = self.client()
        open_ = self._open_batches()
        for batch_id in list(open_):                 # a batch of this round from an interrupted run
            keys = set(open_[batch_id]["keys"])
            if keys and keys <= set(keyed):
                self.log(f"  {label}: collecting batch {batch_id} from an interrupted run")
                self._wait_and_collect(client, batch_id, keyed, results, label, 0, len(keys))
                open_.pop(batch_id)
                self._save_open(open_)
        todo = [k for k in keyed if k not in results]
        for round_no in (1, 2):                      # errored or expired requests are sent once more
            if not todo:
                break
            worst = sum(self.batch_estimate(keyed[k][0], keyed[k][1]["request"]) for k in todo)
            with self.lock:
                if self.spent + self.reserved + worst > self.max_usd:
                    raise BudgetExceeded(f"cost brake: spent {self.spent:.4f} USD, batch of {len(todo)} {label} "
                                         f"calls estimated at {worst:.4f}, limit {self.max_usd:.2f}")
            batch = client.messages.batches.create(
                requests=[{"custom_id": k, "params": keyed[k][1]["request"]} for k in todo])
            open_[batch.id] = {"label": label, "keys": todo}
            self._save_open(open_)
            self.log(f"  {label}: batch {batch.id}, {len(todo)} requests (round {round_no}, "
                     f"brake estimate {worst:.4f} USD)")
            todo = self._wait_and_collect(client, batch.id, keyed, results, label, round_no, len(todo))
            open_.pop(batch.id)
            self._save_open(open_)
        return [results.get(call_key(k, r, rep)[0]) for k, r, rep in calls]
