"""Evaluate manually curated synthetic prompt cases (not an independent benchmark)."""
from pathlib import Path
import json
from casepilot.agent import EvidenceAgent


def main():
    questions=json.loads((Path(__file__).parent/"questions.json").read_text())
    agent=EvidenceAgent()
    results=[]
    for expected_route,expected_status,question in questions:
        result=agent.run(question)
        route_ok=expected_route is None or result["route"]==expected_route
        status_ok=result["status"]==expected_status
        results.append({"question":question,"expected_route":expected_route,"route":result["route"],
                        "expected_status":expected_status,"status":result["status"],
                        "pass":route_ok and status_ok})
    total=sum(r["pass"] for r in results)
    print(json.dumps({"passing":total,"total":len(results),"cases":results},indent=2))
    return 0 if total==len(results) else 1


if __name__=="__main__":
    raise SystemExit(main())
