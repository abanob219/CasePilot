# Build your own evidence agent, step by step

This tutorial builds the ideas behind CasePilot from first principles. No paid API, GPU, or model download is needed. The supplied app is a small learning project, not a general-purpose assistant.

## 1. Start with a task contract

Before picking frameworks, write down:

- What should the agent do? Answer questions about a local fictional depot dataset.
- What must it **not** do? Make changes, contact other systems, invent data, or execute arbitrary instructions.
- What do its outputs look like? A response containing record IDs, tool calls, and uncertainty.
- What is the stopping rule? Stop after at most eight traced steps or earlier when there is no evidence.

In a production design, expand these boundaries with explicit authorization, stronger data handling, monitored execution, and evaluation against representative data. Do not simply expose this educational service to the internet.

## 2. Run the baseline project

```sh
make
make test
python -m casepilot --question "Compare north and south depots"
```

Try each sample from [the README](../README.md). Read the JSON `trace` array before reading the final answer. Notice that a comparison calls the calculation tool once per site, while an investigation calls retrieval over a constrained subset.

## 3. Implement a minimal agent in Python

Save the following as `mini_agent.py` and run it with Python 3.11+. This is a deliberately tiny, deterministic prototype. It demonstrates the interface between intent, tool, and evidence.

```python
from dataclasses import dataclass

@dataclass(frozen=True)
class ShipmentRecord:
    id: str
    site: str
    shipments: int
    late: int

records = [
    ShipmentRecord("A", "north", 10, 3),
    ShipmentRecord("B", "north", 30, 3),
    ShipmentRecord("C", "south", 20, 1),
]

def late_rate(site: str) -> dict:
    rows = [r for r in records if r.site == site]
    total = sum(r.shipments for r in rows)
    if not total:
        return {"status": "abstained", "citations": []}
    return {
        "status": "answered",
        "late_rate": 100 * sum(r.late for r in rows) / total,
        "citations": [r.id for r in rows],
    }

def agent(question: str) -> dict:
    words = set(question.lower().split())
    if not {"late", "rate"} <= words or not (words & {"north", "south"}):
        return {"status": "abstained", "citations": [], "trace": []}
    site = sorted(words & {"north", "south"})[0]
    result = late_rate(site)
    return {**result, "trace": [{"tool": "late_rate", "site": site}]}

if __name__ == "__main__":
    result = agent("north late rate")
    assert result["late_rate"] == 15.0
    assert result["citations"] == ["A", "B"]
    assert agent("weather forecast tomorrow")["status"] == "abstained"
    print(result)
```

The key detail is that the calculation is weighted by shipment count: (3 + 3)/(10 + 30) = 15%, not the unweighted mean of 30% and 10%. The source IDs make the calculation checkable.

Exercise: add a test covering a site with no records. Expected behavior is abstention, not 0% late.

## 4. Replace rigid routing with a trained classifier

A router predicts which family of tool is appropriate. CasePilot uses a multinomial Naive Bayes classifier fitted on the 45 examples in `data/intents.json`. For each intent `c`, it estimates:

```text
log score(c) = sum for known token w of log((count(w,c)+1)/(total(c)+V))
```

Where V is vocabulary size. Adding one prevents zero probabilities. A normalized score is useful for routing decisions, not a guarantee of correctness; the sample implementation rejects scores below 0.5 and questions with fewer than two known tokens.

Run a small isolated example:

```python
from casepilot.agent import IntentModel

router = IntentModel({
    "measure": ["calculate delivery percentage", "count shipments"],
    "policy": ["incident approval rules", "rollback policy"],
})
print(router.classify("calculate delivery percentage"))
print(router.classify("purple galaxy"))
```

- The first question should favor measurement.
- The second is entirely out of vocabulary and must return unknown.

Exercise: add paraphrases that are not part of the existing examples. Split them into train and evaluation files. Report the number of correct routes, incorrect routes, and abstentions. Avoid interpreting scores as calibrated probabilities on such a small dataset.

## 5. Provide typed tools, not command strings

A tool is a narrow function with a defined input and output, not a free-form instruction string. CasePilot exposes these read-only operations:

| Tool | Input | Output |
|---|---|---|
| Native evidence search | question string, validated site/kind sets, bounded k | document IDs, BM25 score, token-match count |
| Aggregate shipments | selected sites, optional exact ISO date | late and total counts, weighted rate, source IDs |
| Search refinement | controlled vocabulary and existing scope | second candidate list |

The native C++ executable accepts a local corpus, query string and maximum result count. Python creates a temporary corpus from known source records and invokes the executable without a shell. This avoids treating text as command syntax.

Inspect it directly:

```sh
printf 'D1\tscanner retry latency\nD2\troad closures rain\n' > /tmp/casepilot-example.tsv
./build/evidence_core /tmp/casepilot-example.tsv scanner 2
```

Expected output includes D1, not D2. Internally the BM25 term frequency saturation and document frequency reward relevant lexical overlap; query coverage weighting prefers a record matching more of the distinct query terms. Ties resolve by identifier. This is a retrieval heuristic, not an assertion of correctness.

## 6. Add a controlled plan and a stopping condition

The plan is not unrestricted autonomy. It is a state machine with a bounded dispatcher:

```text
QUESTION
  -> CLASSIFY
  -> VALIDATE domain, site and date
  -> SEARCH or AGGREGATE
  -> optional constrained search refinement
  -> VALIDATE citations
  -> ANSWER / PARTIAL / ABSTAIN
```

Each tool invocation records its name, validated parameters and return value. The dispatch helper increments the trace length and checks the global eight-step budget before each call. Refined search can only change lexical terms, not expand the allowed site and record kinds.

Exercise: set a smaller step budget locally. Test how the compare-all workflow behaves; a robust design should return an explicit budget error or abstain rather than proceed indefinitely.

## 7. Ground every claim

For a retrieval claim, quote the selected evidence record. For a calculation claim, emit the arithmetic result and cite all rows in the denominator. Verify that every citation ID appears in the allowed local catalog. Do not infer root cause from two correlated events.

A minimal citation unit test:

```python
from casepilot.agent import EvidenceAgent

a = EvidenceAgent()
r = a.run("Compare north and south depots")
for claim in r["claims"]:
    assert claim["citations"]
    assert set(claim["citations"]) <= set(r["references"])
```

This proves identifier integrity, not universal truth. For real-world use also test semantic entailment, freshness, correct scope, contradictory records and source reliability. CasePilot labels hypotheses and provides a partial response to incident investigations.

## 8. Extend the system safely

A small extension could be a **local shipment volume summary** tool. Add a pure function taking only an allowlisted site and exact date, returning shipment counts plus citations from records in the existing catalog. Write tests for valid records, absent data, invalid site/date and citation scope. Integrate it behind a fixed dispatch branch, increment the budget, and show its result in the trace.

Do **not** make the user's text an executable function name, shell command, file path, network destination or credential. If you later explore a generative model as a router, constrain its output to structured intent and allowed parameters, validate them independently, constrain data exposure, and require human approval for any external side effect. This prototype intentionally has no external-action tools.

## 9. Expose a user interface

The provided Python HTTP server is loopback-only. It accepts a single JSON property, `question`, and enforces type and length checks.

```sh
make serve
# in another terminal
curl --json '{"question":"Compare north and south depots"}' http://127.0.0.1:8774/api/ask
```

Use browser controls to select example questions and inspect the source panel. The UI builds text nodes rather than injecting agent output as markup. It is a local development demo, not a public SaaS server.

## 10. Test, document, and publish transparently

```sh
make test
PYTHONPATH=. python tests/browser_smoke.py  # optional Chromium test
```

A useful portfolio release contains:

- a README explaining the problem, architecture, requirements and reproducible commands;
- a screenshot captured from the actual working application or a clearly labeled example-output illustration;
- tests for the normal path, malformed input, empty evidence, wrong scope and tool budget;
- synthetic sample data clearly labeled; no passwords or private datasets;
- a license and clear limitations;
- a concise explanation of where assistance was used and what the author can explain independently.

Review `git status`, run tests, and commit only source, documentation, and intended visuals. Keep `build/`, virtual environments and private data out of Git. Create your own repository and push the reviewed source under your account. A meaningful portfolio demonstrates reasoning, testing, and maintainability; never claim generated code was independently authored or proven in production.

## Further exercises

1. Evaluate held-out intent examples and report abstention alongside accuracy.
2. Add a local synonym table for retrieval and demonstrate both improvements and false positives.
3. Add an exact-date missing-data response and verify citations never cross the selected date.
4. Add explanation of ties in comparison without changing arithmetic.
5. Explain the classifier, BM25 and the bounded plan to a peer, then implement one improvement yourself.
