# CasePilot

**An evidence-first local AI agent for operations research.**

CasePilot turns natural-language questions about a fictional logistics operation into a bounded sequence of read-only retrieval and calculation tools. It produces a source-grounded response with citations, explicit hypotheses, and an inspectable execution trace instead of inventing facts.

![CasePilot comparison output, rendered from the real agent result](docs/example-output.svg)

*Illustration generated directly from the CLI result; not a browser screenshot.*

> AI-assisted educational portfolio prototype. All records are fictional. The agent uses a small trained intent classifier and deterministic tool orchestration, not a general-purpose LLM or autonomous external-action system.

## What this project demonstrates

| Layer | Implementation |
|---|---|
| Intent routing | Laplace-smoothed multinomial Naive Bayes trained from 45 bundled examples, with uncertainty gating and explicit comparison-keyword routing |
| Native retrieval | C++20 BM25 scoring, unique query terms, deterministic ranking, coverage weighting, validated limit and corpus format |
| Agent loop | Domain/scope validation → route → bounded read-only tool call(s) → evidence validation → answer or abstention |
| Calculations | Shipment-weighted late-delivery rates, site comparison, tie-aware highest-rate reporting |
| Grounding | Every emitted claim contains stable record IDs; original records are inspectable in the UI |
| Local interface | Python CLI, loopback-only HTTP server, responsive dashboard and clickable citations |

## Quick start

Requirements: Python 3.11+ and a C++20 compiler. No API key, Python dependencies, cloud infrastructure or database required. Linux/macOS: use Make; Windows can use WSL or CMake with a supported compiler.

```sh
make
make test
make serve
```

Open **http://127.0.0.1:8774**. Use the four sample cards or type your own question. Stop the server with Ctrl+C.

CLI example:

```sh
python -m casepilot --question "Compare north and south depots"
```

This returns JSON with intent, confidence, claims, citations, source records, and ordered tool trace. The sample data give North 56 late of 300 shipments (18.67%) and South 48 of 300 (16.00%). These are exact calculations over fictional records, not real operational outcomes.

### Supported questions

- **Investigate:** "Why did delivery delays happen at north depot?"
- **Measure:** "Calculate late delivery rate for south on 2025-05-06"
- **Compare:** "Compare north and south depots"
- **Policy:** "What is rollback approval policy?"
- **Abstain:** "How many moons orbit Jupiter?"

Sites: north, south, east, west, or explicit all-site questions. Omit dates for the full synthetic metric period or use one exact ISO date.

## Architecture

![CasePilot agent architecture](docs/architecture.svg)

```mermaid
flowchart LR
  Q[Question] --> I[Naive Bayes intent router]
  I --> G[Domain and scope checks]
  G --> T[Bounded tool dispatcher]
  T --> R[C++20 BM25 retrieval]
  T --> M[Python shipment aggregation]
  R --> V[Evidence and citation checks]
  M --> V
  V --> A[Response or abstention]
  T --> X[Inspectable trace]
  A --> UI[Dashboard / CLI]
  X --> UI
```

Retrieval and comparisons never send data to a third party. The query is passed to the native executable as a separate argument, not shell code. The HTTP API accepts only a bounded JSON question; tools cannot be supplied by the browser. The local server is not intended for public deployment.

## Learn to build your own agent

**[Step-by-step guide: Build your own evidence agent](docs/BUILD_YOUR_OWN_AGENT.md)** includes a minimal runnable agent, a routing classifier exercise, typed read-only tools, evidence-grounding checks, adding a new tool, tests, dashboard integration and a publishing checklist.

## Test results

- 29 automated tests pass (native ranking, agent logic, evidence boundaries, HTTP/JSON API).
- 22/22 manually curated evaluation questions pass their expected route/status checks (synthetic fixtures created during development, not independent validation).
- Optional Chromium click-through script is included but was not run successfully in this environment: Chromium was absent, and its download was unavailable. The HTTP/JSON dashboard endpoints passed.
- Reproduce: `make test`; browser smoke requires `pip install playwright` and `python -m playwright install chromium`: `PYTHONPATH=. python tests/browser_smoke.py`.

Re-run the curated checks: `PYTHONPATH=. python evaluation/run.py`. The tests use synthetic records. They do not establish production accuracy, security certification, scalable throughput, or suitability for real operations.

## Limitations

- A small supervised classifier routes the question; its normalized scores are not calibrated probabilities. It may misclassify or abstain on paraphrases outside the training phrases.
- Lexical retrieval may miss synonyms. Candidate ranking is not proof of relevance or causal truth. Sources explicitly distinguish hypotheses from observations; investigations remain partial rather than claiming confirmation.
- No date ranges, real fleet data, plugins, external-tool execution, user uploads, or autonomous actions. Only supported synthetic sites and exact-date filters are available.
- No LLM is installed or invoked. Natural-language claims are grounded snippets or template-rendered calculations, not model-generated prose.
- The local HTTP server is a development/demo entry point, not a production deployment.

See [implementation](casepilot/agent.py) and [test suite](tests/test_casepilot.py). MIT licensed.
