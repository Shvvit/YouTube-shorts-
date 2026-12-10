#!/usr/bin/env python3
"""Secondary Wikipedia cross-check for every factual scene; not a truth oracle."""
from __future__ import annotations
import json
import re
import sys
import time
from pathlib import Path
import requests

ROOT = Path(__file__).resolve().parent
SHORT = ROOT / "short.json"
RESEARCH = ROOT / "research"
API = "https://en.wikipedia.org/w/api.php"
HEADERS = {"User-Agent": "ShvvitShorts/1.0 (educational fact-check; GitHub project)"}
STOP = set("this that with from when where they their there into than then have has been were will would could should about after before because which while through each more most very some such also only over under its the and for are was not but can how why who what".split())

def keywords(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]+", text.casefold()) if len(w) >= 4 and w not in STOP}

def compare_claim(claim: str, extract: str) -> dict:
    """Measure lexical overlap without treating it as factual verification."""
    wanted = keywords(claim)
    found = wanted & keywords(extract)
    ratio = len(found) / max(1, len(wanted))
    return {
        "status": "manual_review",
        "text_overlap_found": len(found) >= 2 and ratio >= 0.35,
        "matched_terms": sorted(found),
        "claim_terms": sorted(wanted),
        "overlap": round(ratio, 3),
    }

def wikipedia_extract(query: str) -> dict | None:
    response = requests.get(API, params={"action":"query","format":"json","list":"search","srsearch":query,"srlimit":1,"utf8":1}, headers=HEADERS, timeout=(10,25))
    response.raise_for_status()
    results = response.json().get("query",{}).get("search",[])
    if not results: return None
    page = results[0]
    detail = requests.get(API, params={"action":"query","format":"json","prop":"extracts","explaintext":1,"exintro":1,"pageids":page["pageid"]}, headers=HEADERS, timeout=(10,25))
    detail.raise_for_status()
    record = detail.json().get("query",{}).get("pages",{}).get(str(page["pageid"]),{})
    return {"title":page.get("title",""),"url":"https://en.wikipedia.org/?curid="+str(page["pageid"]),"extract":record.get("extract","")}

def run() -> dict:
    short=json.loads(SHORT.read_text(encoding="utf-8"))
    report={"provider":"Wikipedia (English)","purpose":"Secondary cross-check only; text overlap is not proof of truth.","checked":[],"summary":{"text_overlap_found":0,"manual_review":0,"unavailable":0}}
    for index, scene in enumerate(short.get("scenes",[]),start=1):
        if scene.get("type") not in {"item","stat","text","hook"}: continue
        claim=str(scene.get("text") or scene.get("title") or "").strip()
        if not claim: continue
        query=" ".join(x for x in (str(scene.get("visual_anchor") or ""),claim) if x)
        item={"scene":index,"claim":claim,"query":query}
        try:
            page=wikipedia_extract(query)
            if not page or not page.get("extract"):
                item.update({"status":"unavailable","note":"No suitable Wikipedia article found."})
                report["summary"]["unavailable"]+=1
            else:
                verdict=compare_claim(claim,page["extract"])
                item.update(verdict)
                if verdict["text_overlap_found"]:
                    item.update({
                        "article":page["title"],
                        "url":page["url"],
                        "note":"Some claim words appear in this article; this is only a search clue, not confirmation. Verify the primary source and article context.",
                    })
                    report["summary"]["text_overlap_found"]+=1
                else:
                    # Do not present an unrelated top search hit as a useful citation.
                    item.update({
                        "candidate_article":page["title"],
                        "note":"Wikipedia returned no clear text overlap. The search result is not treated as a relevant source; verify against the primary source.",
                    })
                report["summary"]["manual_review"]+=1
        except (requests.RequestException,ValueError,KeyError) as exc:
            item.update({"status":"unavailable","note":f"Wikipedia lookup failed: {exc}"})
            report["summary"]["unavailable"]+=1
        report["checked"].append(item)
        print(f"Wikipedia check scene {index}: {item['status']}")
        time.sleep(0.15)
    RESEARCH.mkdir(exist_ok=True)
    (RESEARCH/"wikipedia_fact_check.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    lines=["# Wikipedia cross-check",""," > Every claim remains MANUAL REVIEW. Keyword overlap is not fact verification; review the linked article and primary source before publication.",""]
    for item in report["checked"]:
        lines.append(f"- Scene {item['scene']}: **{item['status']}** — {item['claim']}")
        if item.get("url"): lines.append(f"  - Article with partial keyword overlap: [{item.get('article','Wikipedia')}]({item['url']})")
        elif item.get("candidate_article"): lines.append(f"  - Unverified search candidate (not cited): {item['candidate_article']}")
        lines.append(f"  - {item.get('note','')}")
    lines += ["",f"Summary: {report['summary']['text_overlap_found']} had keyword overlap; {report['summary']['manual_review']} require manual review; {report['summary']['unavailable']} unavailable. No claim is auto-approved."]
    (RESEARCH/"wikipedia_fact_check.md").write_text("\n".join(lines)+"\n",encoding="utf-8")
    print("Wikipedia cross-check saved; primary-source review remains mandatory.")
    return report

if __name__=="__main__":
    try: run()
    except Exception as exc:
        print(f"WIKIPEDIA FACT-CHECK ERROR: {exc}",file=sys.stderr)
        raise SystemExit(1)
