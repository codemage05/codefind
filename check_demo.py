"""Compare every ranked development result before shipping a browser build."""
import json
import subprocess
from export_demo import export
from snapshot import ROOT, find

if __name__ == "__main__":
    export(ROOT / "dist")
    questions = [json.loads(line)["question"] for line in (ROOT / "dev.jsonl").read_text().splitlines()]
    questions.extend(["dispatch_hook", "raise_for_status", "redirects", "merge headers", "zzznoresults"])
    cases = [(question, find(question)) for question in questions]
    subprocess.run(["node", "browser/parity.mjs"], input=json.dumps(cases), text=True,
                   cwd=ROOT, check=True)
