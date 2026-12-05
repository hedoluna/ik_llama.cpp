#!/usr/bin/env python3
"""
sweep_unified_suite.py — Runner unificato che esegue sui modelli locali:
  1. Core Coding Suite (9 task algoritmici, 56 test unitari esatti)
  2. Agentic & Rigor Pack (Strict JSON, Diff Search/Replace, Tool Gating, Concorrenza)
Salva i risultati aggiornati e normalizzati in sweep_unified_leaderboard.json
"""
from __future__ import annotations
import json
import os
import re
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

REPO = Path(r"D:\repos\ik-llama-bench")
IK_SERVER = Path(r"D:\repos\ik_llama.cpp\build\bin\Release\llama-server.exe")
BENCH_SCRIPT = Path(r"D:\repos\ralph-local\coding_benchmark.py")
AGENTIC_SCRIPT = REPO / "unified_agentic_benchmark.py"
OUTPUT_JSON = REPO / "sweep_unified_leaderboard.json"

HOST = "127.0.0.1"
PORT = 1234
PY_CMD = r"D:\repos\trading-algo\.venv-py312\Scripts\python.exe"

# Modelli residenti su D:\repos\ik_llama.cpp\models da testare
MODELS_TO_TEST = [
    {
        "label": "MiniCPM5-2B-Q4_K_M",
        "path": Path(r"D:\repos\ik_llama.cpp\models\MiniCPM5-2B-Q4_K_M.gguf"),
        "extra": ["-ngl", "99", "--jinja"],
        "tier": "edge"
    },
    {
        "label": "NVIDIA-Nemotron3-Nano-4B-Q4_K_M",
        "path": Path(r"D:\repos\ik_llama.cpp\models\NVIDIA-Nemotron3-Nano-4B-Q4_K_M.gguf"),
        "extra": ["-ngl", "99", "--jinja"],
        "tier": "compact"
    },
    {
        "label": "ibm-granite-4.1-8b-Q4_K_M",
        "path": Path(r"D:\repos\ik_llama.cpp\models\ibm-granite_granite-4.1-8b-Q4_K_M.gguf"),
        "extra": ["-ngl", "99", "--jinja", "--reverse-prompt", "<|end_of_text|>", "--reverse-prompt", "<|start_of_role|>"],
        "tier": "mid"
    },
    {
        "label": "Qwen3-8B-Q4_K_M",
        "path": Path(r"D:\repos\ik_llama.cpp\models\Qwen3-8B-Q4_K_M.gguf"),
        "extra": ["-ngl", "99", "--reasoning", "off", "--chat-template-kwargs", '{"enable_thinking":false}', "--jinja"],
        "tier": "mid"
    },
    {
        "label": "ornith-1.0-9b-Q4_K_M",
        "path": Path(r"D:\repos\ik_llama.cpp\models\ornith-1.0-9b-Q4_K_M.gguf"),
        "extra": ["-ngl", "99", "--jinja"],
        "tier": "mid"
    },
    {
        "label": "Mellum2-12B-A2.5B-Instruct-Q4_K_M",
        "path": Path(r"D:\repos\ik_llama.cpp\models\Mellum2-12B-A2.5B-Instruct-Q4_K_M.gguf"),
        "extra": ["-ngl", "99", "--n-cpu-moe", "12", "--reasoning", "off", "--jinja"],
        "tier": "moe-12b"
    },
    {
        "label": "daily-Qwen3.6-35B-A3B-IQ3_K_R4",
        "path": Path(r"D:\repos\ik_llama.cpp\models\Qwen3.6-35B-A3B-IQ3_K_R4.gguf"),
        "extra": ["-ngl", "95", "--n-cpu-moe", "30", "--reasoning", "off",
                  "-ctk", "q4_0", "-ctv", "q8_0", "-b", "1024", "-ub", "256",
                  "--chat-template-kwargs", '{"enable_thinking":false}', "--jinja"],
        "tier": "moe-35b"
    },
    {
        "label": "quality-Qwen3.6-35B-A3B-Opus-Distill",
        "path": Path(r"D:\repos\ik_llama.cpp\models\Qwen3.6-35B-A3B-Opus-Distill-IQ3_K_R4.gguf"),
        "extra": ["-ngl", "95", "--n-cpu-moe", "30", "--reasoning", "off",
                  "-ctk", "q4_0", "-ctv", "q8_0", "-b", "1024", "-ub", "256",
                  "--chat-template-kwargs", '{"enable_thinking":false}', "--jinja"],
        "tier": "moe-35b"
    },
    {
        "label": "ornith-1.0-35b-IQ3_K_R4",
        "path": Path(r"D:\repos\ik_llama.cpp\models\ornith-1.0-35b-IQ3_K_R4.gguf"),
        "extra": ["-ngl", "95", "--n-cpu-moe", "30",
                  "-ctk", "q4_0", "-ctv", "q8_0", "-b", "1024", "-ub", "256",
                  "--chat-template-kwargs", '{"enable_thinking":false}', "--jinja"],
        "tier": "moe-35b"
    }
]

def kill_server():
    subprocess.run(["taskkill", "/F", "/IM", "llama-server.exe"], capture_output=True)
    time.sleep(2)

def wait_server_ready(max_wait: int = 120) -> bool:
    url = f"http://{HOST}:{PORT}/v1/models"
    t0 = time.time()
    while time.time() - t0 < max_wait:
        try:
            req = urllib.request.Request(url)
            with urllib.request.urlopen(req, timeout=2) as r:
                if r.status == 200:
                    return True
        except Exception:
            pass
        time.sleep(1)
    return False

def start_server(model_path: Path, extra: list[str]) -> subprocess.Popen:
    cmd = [
        str(IK_SERVER),
        "--model", str(model_path),
        "--host", HOST,
        "--port", str(PORT),
        "-c", "8192",
        "-fa", "on"
    ] + extra
    log_file = REPO / "current_server_sweep.log"
    f = open(log_file, "w", encoding="utf-8")
    return subprocess.Popen(cmd, stdout=f, stderr=subprocess.STDOUT)

def run_coding_bench(model_label: str) -> dict:
    try:
        cp = subprocess.run([PY_CMD, str(BENCH_SCRIPT), "--models", model_label], capture_output=True, text=True, timeout=500)
        out = cp.stdout or ""
    except subprocess.TimeoutExpired:
        print(f"  [!] Timeout scaduto per coding_bench su {model_label}")
        return {
            "coding_passed": 0,
            "coding_total": 56,
            "coding_time_s": 500.0,
            "coding_valid": False,
            "error": "Timeout"
        }
    except Exception as exc:
        print(f"  [!] Eccezione per coding_bench su {model_label}: {exc}")
        return {
            "coding_passed": 0,
            "coding_total": 56,
            "coding_time_s": 0.0,
            "coding_valid": False,
            "error": str(exc)
        }

    # Parse Test totali: X/56
    m_tot = re.search(r"Test totali:\s*(\d+)/(\d+)", out)
    m_time = re.search(r"Tempo totale:\s*([\d.]+)s", out)
    m_res = re.search(r"RISULTATO:\s*\[(OK|X)\]\s*(\w+)", out)
    
    # Calculate passed tests
    passed = int(m_tot.group(1)) if m_tot else 0
    total = int(m_tot.group(2)) if m_tot else 56
    t_sec = float(m_time.group(1)) if m_time else 0.0
    valid = bool(m_res and m_res.group(1) == "OK")
    return {
        "coding_passed": passed,
        "coding_total": total,
        "coding_time_s": t_sec,
        "coding_valid": valid
    }

def run_agentic_pack() -> dict:
    try:
        cp = subprocess.run([PY_CMD, str(AGENTIC_SCRIPT)], capture_output=True, text=True, timeout=300)
        out = cp.stdout or ""
    except Exception as exc:
        print(f"  [!] Errore durante agentic pack: {exc}")
        out = ""
    
    json_pass = "[PASS] strict_json_schema" in out
    patch_pass = "[PASS] search_replace_patch" in out
    tool_pass = "[PASS] tool_calling_and_gating" in out
    conc_pass = "[PASS] concurrency_queue" in out
    
    score = sum([json_pass, patch_pass, tool_pass, conc_pass])
    return {
        "agentic_score": f"{score}/4",
        "agentic_passed": score,
        "agentic_total": 4,
        "details": {
            "strict_json": json_pass,
            "diff_patch": patch_pass,
            "tool_gating": tool_pass,
            "concurrency": conc_pass
        }
    }

def main():
    print("=" * 70)
    print("AVVIO UNIFIED SUITE: CODING (56 TEST) + AGENTIC PACK (4 TEST)")
    print("=" * 70)
    
    # Carica risultati parziali se presenti
    results = []
    if OUTPUT_JSON.exists():
        try:
            with open(OUTPUT_JSON, "r", encoding="utf-8") as f:
                results = json.load(f)
        except Exception:
            results = []
            
    existing_labels = {r["label"] for r in results}
    
    for cfg in MODELS_TO_TEST:
        label = cfg["label"]
        p = cfg["path"]
        if not p.exists():
            print(f"[-] Modello non trovato su disco: {p}")
            continue
            
        if label in existing_labels:
            print(f"[*] Modello {label} già testato nella leaderboard unificata. Salto (resume).")
            continue
            
        print(f"\n>>> TESTING MODELLO: {label} [{cfg['tier']}]")
        kill_server()
        
        proc = start_server(p, cfg["extra"])
        if not wait_server_ready(max_wait=90):
            print(f"  [!] Server fallito all'avvio per {label}")
            kill_server()
            continue
            
        print("  Server pronto. Esecuzione Coding Bench (56 test)...")
        coding_res = run_coding_bench(label)
        print(f"  Coding: {coding_res['coding_passed']}/{coding_res['coding_total']} ({coding_res['coding_time_s']:.1f}s) - Valid: {coding_res['coding_valid']}")
        
        print("  Esecuzione Agentic & Rigor Pack (4 test)...")
        agentic_res = run_agentic_pack()
        print(f"  Agentic Rigor: {agentic_res['agentic_score']} (JSON: {agentic_res['details']['strict_json']}, Patch: {agentic_res['details']['diff_patch']}, Tool: {agentic_res['details']['tool_gating']}, Conc: {agentic_res['details']['concurrency']})")
        
        kill_server()
        
        record = {
            "label": label,
            "tier": cfg["tier"],
            "model_path": str(p),
            "coding": coding_res,
            "agentic": agentic_res,
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S")
        }
        
        # Aggiorna lista
        results = [r for r in results if r["label"] != label] + [record]
        with open(OUTPUT_JSON, "w", encoding="utf-8") as f:
            json.dump(results, f, indent=2)
            
    print("\n" + "=" * 70)
    print("UNIFIED SUITE COMPLETATA CON SUCCESSO!")
    print(f"Risultati salvati in: {OUTPUT_JSON}")
    print("=" * 70)

if __name__ == "__main__":
    main()
