import sys, json, tempfile
from pathlib import Path
sys.path.insert(0, r"D:\repos\ik-llama-bench\scripts")
from agent_fixtures import create
import agent_top5 as h
run = Path(sys.argv[1]); work = run / "workspace"
fresh = Path(tempfile.mkdtemp()) / "w"
create("dag", fresh)
allowed = {"planner.cjs", "graph.cjs"}
protected = [p.name for p in fresh.iterdir() if p.name not in allowed]
immutable = all(h.digest(work / n) == h.digest(fresh / n) for n in protected)
row = json.loads((run / "result.json").read_text(encoding="utf-8"))
row["protected_unchanged"] = immutable
row["passed"] = row["exit"] == 0 and row["verification"]["returncode"] == 0 and immutable
row["rescored_note"] = "dag: graph.cjs is an allowed target (fixture targets); protected files compared to a fresh fixture"
h.save(run / "result.json", row)
print(run.name, "protected", protected, "immutable", immutable, "passed", row["passed"])
