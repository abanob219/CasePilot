"""Read-only tools, supervised intent routing, and bounded evidence synthesis."""
from __future__ import annotations

import json
import math
from collections import Counter
from pathlib import Path
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
SITES = ("north", "south", "east", "west")
WORDS = re.compile(r"[a-z0-9]+")
MAX_TOOLS = 8


def words(value):
    return WORDS.findall(value.lower())


class IntentModel:
    """Laplace-smoothed multinomial Naive Bayes with an OOV abstention gate."""

    def __init__(self, examples):
        self.counts = {label: Counter(words(" ".join(queries))) for label, queries in examples.items()}
        self.vocab = set().union(*(c.keys() for c in self.counts.values()))
        self.total = {label: sum(c.values()) for label, c in self.counts.items()}

    def classify(self, query):
        known = [w for w in words(query) if w in self.vocab]
        if len(known) < 2:
            return "unknown", 0.0
        scores = {}
        size = len(self.vocab)
        for label, counts in self.counts.items():
            scores[label] = sum(math.log((counts[w] + 1) / (self.total[label] + size)) for w in known)
        best = max(scores, key=scores.get)
        normalizer = sum(math.exp(s - scores[best]) for s in scores.values())
        confidence = 1 / normalizer
        if confidence < .50:
            return "unknown", confidence
        return best, confidence


class EvidenceAgent:
    def __init__(self, data_path=ROOT / "data/cases.json", executable=ROOT / "build/evidence_core"):
        data = json.loads(Path(data_path).read_text())
        self.dataset = data["dataset"]
        self.docs = {d["id"]: d for d in data["documents"]}
        self.metrics = {m["id"]: m for m in data["metrics"]}
        if len(self.docs) != len(data["documents"]) or len(self.metrics) != len(data["metrics"]):
            raise ValueError("duplicate evidence identifiers")
        if set(self.docs) & set(self.metrics):
            raise ValueError("overlapping identifiers")
        for m in self.metrics.values():
            if type(m["shipments"]) is not int or type(m["late"]) is not int:
                raise ValueError("metric counts must be integers")
            if m["site"] not in SITES or not 0 <= m["late"] <= m["shipments"]:
                raise ValueError("invalid shipment metric")
        self.executable = Path(executable)
        self.intent = IntentModel(json.loads((ROOT / "data/intents.json").read_text()))

    def search(self, query, sites, kinds, limit=5):
        """Only the bundled corpus is searched. No shell/network or arbitrary paths."""
        if not 1 <= limit <= 10:
            raise ValueError("limit outside 1..10")
        eligible = [d for d in self.docs.values() if d["site"] in sites and d["kind"] in kinds]
        if not eligible:
            return []
        with tempfile.TemporaryDirectory(prefix="casepilot-") as directory:
            index = Path(directory) / "corpus.tsv"
            index.write_text("".join(f'{d["id"]}\t{d["site"]} {d["title"]} {d["text"]}\n' for d in eligible))
            process = subprocess.run([str(self.executable), str(index), query, str(limit)],
                                     text=True, capture_output=True, timeout=3, check=True)
        result = []
        for row in process.stdout.splitlines():
            identifier, score, matched = row.split("\t")
            if identifier not in self.docs or identifier not in {d["id"] for d in eligible}:
                raise RuntimeError("unexpected candidate from retrieval engine")
            result.append({"id": identifier, "score": round(float(score), 4), "matches": int(matched)})
        return result

    def aggregate(self, sites, date=None):
        rows = [m for m in self.metrics.values() if m["site"] in sites and (date is None or m["date"] == date)]
        if not rows or not sum(m["shipments"] for m in rows):
            return None
        n, late = sum(m["shipments"] for m in rows), sum(m["late"] for m in rows)
        return {"shipments": n, "late": late, "rate": round(100 * late / n, 2),
                "citations": [m["id"] for m in rows]}

    def run(self, query):
        if not isinstance(query, str) or not query.strip() or len(query) > 400:
            raise ValueError("question must be 1..400 characters")
        text = query.strip()
        tokens = words(text)
        sites = [s for s in SITES if s in tokens]
        # Policy lookup does not require depot names. Other routes require a named site
        # or an explicit all-site comparison/measurement.
        label, confidence = self.intent.classify(text)
        dates = re.findall(r"\b\d{4}-\d{2}-\d{2}\b", text)
        date = dates[0] if dates else None
        prediction = label
        route = label
        # Explicit comparative language resolves ambiguity between metric and comparison routes.
        # Keep the underlying classifier result and score visible, rather than treating the
        # deterministic override as a calibrated prediction.
        if {"compare", "rank", "contrast"}.intersection(tokens) and label in {"measure", "compare"}:
            route = label = "compare"
        trace = [{"tool": "route_intent", "input": text, "output": label,
                  "confidence": round(confidence, 3), "classifier_prediction": prediction}]
        claims = []
        reasons = []

        def call(tool, params, function):
            if len(trace) >= MAX_TOOLS:
                raise RuntimeError("tool budget reached")
            result = function()
            trace.append({"tool": tool, "input": params, "output": result})
            return result

        def claim(sentence, citations, kind):
            if not citations or any(i not in self.docs and i not in self.metrics for i in citations):
                raise RuntimeError("claim requires known evidence")
            claims.append({"text": sentence, "citations": citations, "kind": kind})

        domain = {"depot", "depots", "shipment", "shipments", "delivery", "deliveries", "parcel", "parcels",
                  "scanner", "incident", "incidents", "policy", "rollback", "escalation", "queue", "lateness"}
        if not domain.intersection(tokens) and not {"customer", "communication"} <= set(tokens):
            reasons.append("Question is outside the fictional logistics evidence domain.")
        elif len(set(dates)) > 1:
            reasons.append("Select one ISO date, or omit the date for the full sample period.")
        elif label == "policy":
            hits = call("search_evidence", {"kinds": ["policy"], "query": text},
                        lambda: self.search(text, ["all"], ["policy"], 3))
            # Route confidence is not evidence confidence; require an actual domain token.
            relevant = [h for h in hits if h["matches"] >= 2]
            for h in relevant[:2]:
                d = self.docs[h["id"]]
                if date is None or d["date"] == date:
                    claim(d["text"], [d["id"]], "policy")
            if not claims:
                reasons.append("No sufficiently matched policy evidence for the requested date.")
        elif label == "unknown":
            reasons.append("No supported intent recognized. Ask about a specific depot, shipment metrics, comparison, or policy.")
        elif not sites and not any(word in tokens for word in ("all", "rank", "overall", "depots")):
            reasons.append("Name north, south, east, west, or ask explicitly about all depots.")
        elif label in ("measure", "compare"):
            selected = sites or list(SITES)
            if label == "compare" and len(selected) < 2:
                reasons.append("Comparison requires at least two named depots or all depots.")
            else:
                for site in selected:
                    result = call("aggregate_shipments", {"site": site, "date": date},
                                  lambda s=site: self.aggregate([s], date))
                    if result:
                        claim(f'{site.title()}: {result["late"]} late of {result["shipments"]} '
                              f'shipments ({result["rate"]:.2f}% late; {100-result["rate"]:.2f}% on time).', result["citations"], "calculation")
                    else:
                        reasons.append(f"No metric records for {site} on the requested date.")
                if label == "compare" and len(claims) >= 2:
                    results = [(row["input"]["site"], row["output"]) for row in trace
                               if row["tool"] == "aggregate_shipments" and row["output"]]
                    highest = max(x[1]["rate"] for x in results)
                    leaders = [site for site, result in results if result["rate"] == highest]
                    claim(f'{", ".join(site.title() for site in leaders)} had the highest observed late rate '
                          f'({highest:.2f}%) among the selected depots.',
                          [i for _, result in results for i in result["citations"]], "calculation")
        elif label == "investigate":
            selected = sites or list(SITES)
            hits = call("search_evidence", {"sites": selected, "query": text},
                        lambda: self.search(text, selected, ["observation", "hypothesis"], 5))
            # Query refinement uses a narrow deterministic vocabulary, only when sparse.
            if len(hits) < 2:
                refined = " ".join(selected + ["incident", "delivery", "queue", "disruption"])
                hits = call("refine_evidence_search", {"sites": selected, "query": refined},
                            lambda: self.search(refined, selected, ["observation", "hypothesis"], 5))
            chosen = [self.docs[h["id"]] for h in hits if date is None or self.docs[h["id"]]["date"] == date]
            for d in chosen[:4]:
                claim(d["text"], [d["id"]], d["kind"])
            if not claims:
                reasons.append("No matched observations for the requested scope.")
            else:
                reasons.append("These observations and hypotheses do not establish a confirmed root cause.")
        else:
            reasons.append("Unsupported intent.")
        references = {}
        for c in claims:
            for identifier in c["citations"]:
                references[identifier] = self.docs[identifier] if identifier in self.docs else self.metrics[identifier]
        return {"question": text, "route": route, "confidence": round(confidence, 3),
                "status": "answered" if claims and not reasons else "partial" if claims else "abstained",
                "claims": claims, "limitations": reasons, "trace": trace,
                "references": references, "tool_budget": MAX_TOOLS, "dataset": self.dataset}
