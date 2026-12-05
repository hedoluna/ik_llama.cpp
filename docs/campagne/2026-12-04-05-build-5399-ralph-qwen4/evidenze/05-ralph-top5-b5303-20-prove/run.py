import hashlib, json, os, socket, subprocess, sys, time
from pathlib import Path
import requests

root = Path(r"D:\repos\ik-llama-bench\scripts")
sys.path.insert(0, str(root))
from agent_fixtures import create
import agent_top5 as historical

out = Path(sys.argv[1])
repo = Path(r"D:\repos\ik_llama.cpp")
binary = repo / "build/bin/Release/llama-server.exe"
long_source = Path(r"C:\temp\ik-repo50k-51655c47-7584-40d0-8e52-51e553d3c978\prompt.txt").read_text(encoding="utf-8")
long_source = long_source[long_source.index("FILE examples/server/server-common.cpp"):long_source.rindex("\nTask:")]
results = []
metadata = {"server_sha256": historical.digest(binary), "ralph_sha256": historical.digest(historical.RALPH), "fixture_sha256": historical.digest(root / "agent_fixtures.py"), "context": 65536, "results": results}
ranking = json.loads((root.parent / "sweep_unified_candidate_leaderboard_b5303.json").read_text(encoding="utf-8-sig"))
for candidate in ranking[:5]:
    model = Path(candidate["model_path"]).stem
    folder = out / model
    folder.mkdir()
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    base = f"http://127.0.0.1:{port}"
    args = [str(binary), "-m", str(repo / "models" / (model + ".gguf")), "--alias", model, "--host", "127.0.0.1", "--port", str(port), "-c", "65536", "-np", "1", "--no-context-shift", "-ngl", "20" if "9b" in model.lower() else "95", "--jinja", "--reasoning", "off", "-ctk", "q4_0", "-ctv", "q8_0", "-b", "1024", "-ub", "256", "-fa", "on", "--webui", "none"] + ([] if "9b" in model.lower() else ["--cpu-moe"])
    print("SERVER", model, flush=True)
    with (folder / "server.log").open("w", encoding="utf-8") as log:
        proc = subprocess.Popen(args, stdout=log, stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NO_WINDOW)
        try:
            for _ in range(90):
                if proc.poll() is not None:
                    raise RuntimeError(f"{model} server exited {proc.returncode}")
                try:
                    if requests.get(base + "/health", timeout=2).ok:
                        break
                except requests.RequestException:
                    pass
                time.sleep(1)
            else:
                raise RuntimeError("health timeout")
            for name, long in [("invoice", False), ("dag", False), ("cache", False), ("invoice", True)]:
                label = name + ("-50k" if long else "")
                run = folder / label
                run.mkdir()
                work = run / "workspace"
                fixture = create(name, work)
                baseline = historical.verify(work)
                if baseline["returncode"] == 0:
                    raise RuntimeError("Fixture unexpectedly passes")
                prd = work / "spec.md"
                if long:
                    prd = run / "long-prd.md"
                    source = long_source + "\nFILE examples/server/server.cpp\n" + (repo/"examples/server/server.cpp").read_text(encoding="utf-8")
                    size = len(long_source)
                    for _ in range(7):
                        context = "Background repository sources for context only. Do not edit them. The real task follows after END BACKGROUND.\n"+source[:size]+"\nEND BACKGROUND\n\n"+fixture["spec"]
                        response = requests.post(base+"/tokenize", json={"content":context}, timeout=30)
                        response.raise_for_status()
                        tokens = len(response.json()["tokens"])
                        if 51000 <= tokens <= 53000:
                            break
                        size = min(len(source), max(1, int(size * 52000 / max(1,tokens))))
                    if not 50000 <= tokens <= 55000:
                        raise RuntimeError(f"Unable to calibrate prompt: {tokens}")
                    prd.write_text(context, encoding="utf-8")
                    print("CALIBRATED", model, tokens, flush=True)
                protected = {p.name: historical.digest(p) for p in work.iterdir() if p.name != fixture["target"]}
                env = os.environ.copy()
                env.update(RALPH_OPENAI_BASE_URL=base+"/v1", RALPH_MODEL=model, RALPH_WORK_DIR=str(work), RALPH_TARGET_FILE=fixture["target"], RALPH_CONTEXT_FILES_JSON=json.dumps(["spec.md","verify.cjs"]+(["graph.cjs"] if name=="dag" else [])), RALPH_PRD_PATH=str(prd), RALPH_TEST_COMMAND="node verify.cjs", RALPH_MAX_ITERATIONS="8", RALPH_MAX_TOKENS="2048", RALPH_HTTP_TIMEOUT="180", RALPH_COMMAND_TIMEOUT_SECONDS="30", RALPH_TASK_MODE="coding", RALPH_READ_ONLY="0", RALPH_CMD_WHITELIST="node verify.cjs", PYTHONIOENCODING="utf-8", RALPH_SYSTEM_PROMPT="You are a senior JavaScript coding agent. Use the provided tools to inspect and repair the repository according to spec.md. Write complete files. Run tests and fix failures. Do not modify tests or specifications. Do not use prose in place of tool calls.")
                print("START", model, label, flush=True)
                start = time.monotonic()
                code = None
                with (run/"agent.log").open("w", encoding="utf-8") as agent_log:
                    try:
                        code = subprocess.run([sys.executable, str(root/"agent_top5.py"), "--worker", "--output", str(run), "--repeat", "1"], cwd=work, env=env, stdout=agent_log, stderr=subprocess.STDOUT, timeout=600).returncode
                    except subprocess.TimeoutExpired:
                        pass
                verification = historical.verify(work)
                immutable = all((work/p).is_file() and historical.digest(work/p)==sha for p,sha in protected.items())
                traces = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(run.glob("http-*.json"), key=lambda p:int(p.stem.split("-")[-1]))]
                usage = [t.get("response",{}).get("usage",{}).get("prompt_tokens") for t in traces]
                row = {"model": model, "fixture": label, "exit": code, "baseline": baseline, "verification": verification, "protected_unchanged": immutable, "passed": code==0 and verification["returncode"]==0 and immutable and (not long or any(n is not None and n>=50000 for n in usage)), "prompt_tokens": usage, "http_statuses": [t.get("http_status") for t in traces], "seconds": round(time.monotonic()-start,1), "server_command": args}
                historical.save(run/"result.json",row)
                results.append(row)
                historical.save(out/"results.json",metadata)
                print("RESULT", model, label, row["passed"], row["seconds"], usage, row["http_statuses"], flush=True)
        finally:
            proc.terminate()
            proc.wait(timeout=15)

