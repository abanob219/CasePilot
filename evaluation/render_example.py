"""Generate a README illustration from actual evaluated agent output (not a UI screenshot)."""
from html import escape
from pathlib import Path
from casepilot.agent import EvidenceAgent, ROOT


def main():
    result=EvidenceAgent().run("Compare north and south depots")
    trace=[step for step in result["trace"] if step["tool"]=="aggregate_shipments"]
    cards=[]
    y=142
    for entry in trace:
        output=entry["output"]
        site=entry["input"]["site"].title()
        rate=output["rate"]
        cards.append(f'''
<rect x="35" y="{y}" width="630" height="121" rx="13" fill="#14243a" stroke="#2d4964"/>
<text x="58" y="{y+30}" font-size="21" font-weight="700">{site} depot</text>
<text x="58" y="{y+61}" font-size="15" fill="#9aacc4">{output['late']} late / {output['shipments']} shipments · {", ".join(output["citations"])}</text>
<rect x="58" y="{y+83}" width="365" height="17" rx="8" fill="#253750"/>
<rect x="58" y="{y+83}" width="{365*rate/100:.2f}" height="17" rx="8" fill="#68e8cb"/>
<text x="634" y="{y+75}" text-anchor="end" font-size="33" font-weight="700" fill="#68e8cb">{rate:.2f}%</text>''')
        y+=135
    out=f'''<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="500" viewBox="0 0 1080 500">
<rect width="1080" height="500" rx="16" fill="#0b1323"/>
<g font-family="system-ui,sans-serif" fill="#e8eff9">
<rect x="35" y="30" width="52" height="52" rx="12" fill="#20544f"/>
<text x="61" y="64" text-anchor="middle" fill="#68e8cb" font-size="19" font-weight="800">CP</text>
<text x="100" y="55" font-size="28" font-weight="800">CasePilot / sample run</text>
<text x="100" y="76" font-size="12" fill="#68e8cb" letter-spacing="1">EVIDENCE WORKBENCH</text>
<text x="35" y="119" font-size="17">{escape(result["question"])}</text>
<rect x="870" y="40" width="175" height="35" rx="17" fill="#173e37" stroke="#346d5e"/>
<text x="957" y="62" text-anchor="middle" font-size="13" fill="#68e8cb" font-weight="bold">{result["status"].upper()}</text>
{"".join(cards)}
<rect x="689" y="142" width="356" height="256" rx="12" fill="#14243a" stroke="#2d4964"/>
<text x="710" y="172" font-size="18" font-weight="700">Execution trace</text>
<text x="710" y="195" font-size="12" fill="#9aacc4">{len(result["trace"])} / {result["tool_budget"]} bounded steps</text>
<g font-size="14">
<text x="710" y="230" fill="#68e8cb">01 · Intent router</text><text x="710" y="252" fill="#9aacc4">Route: {result["route"]}</text>
<text x="710" y="284" fill="#68e8cb">02 · Aggregate north shipments</text><text x="710" y="306" fill="#9aacc4">Citations: M01, M02, M03</text>
<text x="710" y="338" fill="#68e8cb">03 · Aggregate south shipments</text><text x="710" y="360" fill="#9aacc4">Citations: M04, M05, M06</text></g>
<rect x="35" y="423" width="1010" height="46" rx="8" fill="#173e37" stroke="#346d5e"/>
<text x="58" y="451" font-size="16" fill="#c7f3e7">{escape(result["claims"][-1]["text"])}</text>
<text x="35" y="487" font-size="10" fill="#9aacc4">Generated from the local CLI · fictional data · illustration, not a screenshot</text></g></svg>'''
    (ROOT/"docs/example-output.svg").write_text(out)


if __name__=="__main__":
    main()
