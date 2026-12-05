#!/usr/bin/env python3
"""
Ralph Agent (Fase 2) - loop autonomo a TOOL NATIVI per ik_llama / OpenAI-compat.

A differenza di ralph.sh (un comando shell per iterazione, estratto a regex), qui
il modello usa il function-calling nativo: emette `tool_calls` strutturati che il
runner esegue con handler locali, riaccodando i risultati come messaggi `tool`.
Il criterio di completamento e' il VERIFY-GATE (RALPH_TEST_COMMAND verde), non un
token del modello.

Tool: read_file, write_file, run_command (whitelist), run_tests, task_done.
Sicurezza: write/letture confinate sotto RALPH_WORK_DIR; comandi whitelistati;
blocco pattern distruttivi; cap iterazioni.

Config via env:
  RALPH_OPENAI_BASE_URL (default http://127.0.0.1:8091/v1)
  RALPH_MODEL           (default: selected_model da .model_config)
  RALPH_WORK_DIR        (default: cwd) - root sandbox per file e comandi
  RALPH_TARGET_FILE     - file che l'agente deve creare/modificare (iniettato)
  RALPH_CONTEXT_FILES   - file read-only iniettati (separati da spazio)
  RALPH_CONTEXT_FILES_JSON - elenco JSON di file workspace o context autorizzati
  RALPH_TASK_MODE        - coding (default) oppure audit (read-only)
  RALPH_TEST_COMMAND    - verify-gate; verde = task completo
  RALPH_MAX_ITERATIONS  (default 12)
  RALPH_MAX_TOKENS      (default 4096)
  RALPH_HTTP_TIMEOUT    (default 900)
  RALPH_SYSTEM_PROMPT   - override del system prompt
"""
import json
import os
import shlex
import subprocess
import sys
import re
from pathlib import Path

try:
    import requests
except ImportError:
    print("ERRORE: pip install requests", file=sys.stderr)
    sys.exit(1)

BASE_URL = os.environ.get("RALPH_OPENAI_BASE_URL", "http://127.0.0.1:8091/v1").rstrip("/")
WORK_DIR = Path(os.environ.get("RALPH_WORK_DIR", os.getcwd())).resolve()
TARGET_FILE = os.environ.get("RALPH_TARGET_FILE", "")
CONTEXT_FILES = os.environ.get("RALPH_CONTEXT_FILES", "").split()
try:
    CONTEXT_FILES = json.loads(os.environ.get("RALPH_CONTEXT_FILES_JSON", "")) or CONTEXT_FILES
except json.JSONDecodeError:
    pass
CONTEXT_FILES = [str(item) for item in CONTEXT_FILES if isinstance(item, str) and item.strip()]
AUTHORIZED_CONTEXT_FILES = {str(Path(item).expanduser().resolve()) for item in CONTEXT_FILES if Path(item).is_absolute()}
TASK_MODE = os.environ.get("RALPH_TASK_MODE", "coding").lower()
READ_ONLY = TASK_MODE == "audit" or os.environ.get("RALPH_READ_ONLY", "0").lower() in {"1", "true", "yes"}
TOOL_CALLS_SEEN = False
LAST_TOOL_BATCH = None
READ_CALLS = 0
CURRENT_ITERATION = 0
TEST_COMMAND = os.environ.get("RALPH_TEST_COMMAND", "")
MAX_ITER = int(os.environ.get("RALPH_MAX_ITERATIONS", "12"))
MAX_TOKENS = int(os.environ.get("RALPH_MAX_TOKENS", "4096"))
AUDIT_READ_LIMIT = int(os.environ.get("RALPH_AUDIT_READ_LIMIT", str(max(4, min(12, MAX_ITER - 2)))))
AUDIT_REPORT_MODE = os.environ.get("RALPH_AUDIT_REPORT_MODE", "compact").lower()
AUDIT_EVIDENCE_ONLY = os.environ.get("RALPH_AUDIT_EVIDENCE_ONLY", "0").lower() in {"1", "true", "yes"}
HTTP_TIMEOUT = int(os.environ.get("RALPH_HTTP_TIMEOUT", "900"))
CMD_TIMEOUT = int(os.environ.get("RALPH_COMMAND_TIMEOUT_SECONDS", "180"))
COMMAND_SANDBOX = os.environ.get("RALPH_COMMAND_SANDBOX", "host").lower()
DOCKER_IMAGE = os.environ.get("RALPH_DOCKER_IMAGE", "node:22-alpine")
if os.environ.get("RALPH_UNTRUSTED_WORKSPACE", "0").lower() in {"1", "true", "yes"}:
    COMMAND_SANDBOX = "docker"

# Prefissi comando ammessi. Override per progetto via RALPH_CMD_WHITELIST
# (lista separata da virgole), es. "pytest,python -m,go test,cargo ,ruff".
_DEFAULT_WHITELIST = "npm ,pnpm ,npx ,node ,tsc ,git status,git diff,ls ,cat ,echo ,pytest,python -m ,go test,cargo "
CMD_WHITELIST = tuple(p for p in os.environ.get("RALPH_CMD_WHITELIST", _DEFAULT_WHITELIST).split(",") if p)
DESTRUCTIVE = ("rm -rf /", "mkfs", "dd if=", "shutdown", "reboot", ":(){", "> /dev")
EVAL_FLAGS = {"-c", "-e", "-p", "--eval", "--print", "-command", "/c", "/k"}
SHELL_META = ("\n", "\r", ";", "&", "&&", "||", "|", ">", "<", "`", "$((")


def model_id() -> str:
    if os.environ.get("RALPH_MODEL"):
        return os.environ["RALPH_MODEL"]
    cfg = Path(__file__).parent / ".model_config"
    if cfg.exists():
        try:
            return json.loads(cfg.read_text(encoding="utf-8"))["selected_model"]
        except Exception:
            pass
    return "local-model"


def _safe_path(rel: str) -> Path:
    """Resolve `rel` under WORK_DIR, rejecting traversal outside the sandbox."""
    p = (WORK_DIR / rel).resolve()
    if WORK_DIR not in p.parents and p != WORK_DIR:
        raise ValueError(f"path fuori dalla sandbox: {rel}")
    return p


def _resolve_read_path(path: str) -> Path:
    candidate = Path(path).expanduser()
    if candidate.is_absolute():
        resolved = candidate.resolve()
        if str(resolved) in AUTHORIZED_CONTEXT_FILES:
            return resolved
        raise ValueError(f"path fuori dalla sandbox: {path}")
    return _safe_path(path)


# ── Tool handlers ──────────────────────────────────────────────────────────

def tool_read_file(path: str, start_line: int = 1, max_lines: int = 120) -> str:
    try:
        if not isinstance(start_line, int) or start_line < 1:
            return "ERRORE read_file: start_line deve essere >= 1"
        if not isinstance(max_lines, int) or max_lines < 1 or max_lines > 120:
            return "ERRORE read_file: max_lines deve essere tra 1 e 120"
        p = _resolve_read_path(path)
        if not p.exists():
            return f"(NON ESISTE: {path})"
        lines = p.read_text(encoding="utf-8").splitlines(keepends=True)
        selected = lines[start_line - 1:start_line - 1 + max_lines]
        bounded = []
        total_chars = 0
        for line in selected:
            if bounded and total_chars + len(line) > 8000:
                break
            bounded.append(line)
            total_chars += len(line)
        selected = bounded
        end_line = start_line + len(selected) - 1
        continuation = f" next_start_line={end_line + 1}" if end_line < len(lines) else ""
        header = f"[file={path} lines={start_line}-{end_line} of {len(lines)} chars={total_chars}{continuation}]"
        return header + "\n" + "".join(selected)
    except Exception as e:
        return f"ERRORE read_file: {e}"


def tool_write_file(path: str, content: str) -> str:
    if READ_ONLY:
        return "BLOCCATO: task audit read-only; write_file non consentito"
    try:
        p = _safe_path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
        return f"OK scritto {path} ({len(content)} char)"
    except Exception as e:
        return f"ERRORE write_file: {e}"


def tool_run_command(command: str) -> str:
    low = command.strip()
    if any(d in low for d in DESTRUCTIVE):
        return "BLOCCATO: comando distruttivo"
    if any(token in low for token in SHELL_META):
        return "BLOCCATO: metacarattere shell non consentito"
    if READ_ONLY and not _is_read_only_command(low):
        return "BLOCCATO: task audit read-only; comando non autorizzato"
    if not any(low.startswith(w) for w in CMD_WHITELIST):
        return f"BLOCCATO: comando non in whitelist ({CMD_WHITELIST})"
    return _run(command)


def tool_run_tests() -> str:
    if not TEST_COMMAND:
        return "Nessun RALPH_TEST_COMMAND configurato"
    if READ_ONLY and not _is_read_only_command(TEST_COMMAND.strip().lower()):
        return "BLOCCATO: task audit read-only; test command non autorizzato"
    return _run(TEST_COMMAND)


READ_ONLY_COMMAND_PREFIXES = ("git status", "git diff", "ls", "cat ", "echo ", "node --version", "python --version", "py --version")


def _is_read_only_command(command: str) -> bool:
    return any(command.startswith(prefix) for prefix in READ_ONLY_COMMAND_PREFIXES)


def _parse_command(command: str) -> list[str]:
    argv = shlex.split(command, posix=False)
    argv = [arg[1:-1] if len(arg) >= 2 and arg[0] == arg[-1] and arg[0] in "\"'" else arg for arg in argv]
    if not argv:
        raise ValueError("comando vuoto")
    for arg in argv[1:]:
        low_arg = arg.lower()
        if low_arg in EVAL_FLAGS or low_arg.startswith("--eval=") or low_arg.startswith("-c="):
            raise ValueError("valutazione codice non consentita")
        if re.match(r"^[a-z]:[\\/]", arg, re.IGNORECASE) or arg.startswith(("/", "\\\\")):
            raise ValueError("path assoluto non consentito")
        if any(part == ".." for part in re.split(r"[\\/]", arg)):
            raise ValueError("path traversal non consentito")
    if argv[0].lower() in {"git", "git.exe"} and any(arg.lower() == "-c" for arg in argv[1:]):
        raise ValueError("override git non consentito")
    return argv


def _run(command: str) -> str:
    try:
        low = command.strip()
        if any(d in low for d in DESTRUCTIVE) or any(token in low for token in SHELL_META):
            return "exit=126\nBLOCCATO: comando non consentito dalla policy shell"
        argv = _parse_command(command)
        if COMMAND_SANDBOX == "docker":
            docker_argv = [
                "docker", "run", "--rm", "--network", "none",
                "--read-only", "--cap-drop=ALL", "--security-opt", "no-new-privileges",
                "--pids-limit", "128", "--cpus", "2", "--memory", "2g",
                "--tmpfs", "/tmp:rw,noexec,nosuid,size=256m",
                "-v", f"{WORK_DIR}:/workspace", "-w", "/workspace",
                DOCKER_IMAGE, *argv,
            ]
            r = subprocess.run(docker_argv, shell=False, cwd=str(WORK_DIR), capture_output=True, text=True, timeout=CMD_TIMEOUT)
        else:
            r = subprocess.run(argv, shell=False, cwd=str(WORK_DIR), capture_output=True, text=True, timeout=CMD_TIMEOUT)
        out = (r.stdout + r.stderr)[-4000:]
        return f"exit={r.returncode}\n{out}"
    except subprocess.TimeoutExpired:
        return f"TIMEOUT dopo {CMD_TIMEOUT}s"
    except Exception as e:
        return f"ERRORE: {e}"


def verify_gate() -> tuple:
    """Esegue il test-gate. Ritorna (green: bool, output: str)."""
    if not TEST_COMMAND:
        return (False, "no test command")
    if READ_ONLY and not _is_read_only_command(TEST_COMMAND.strip().lower()):
        return (False, "BLOCCATO: task audit read-only; test command non autorizzato")
    r = _run(TEST_COMMAND)
    return (r.startswith("exit=0"), r)


def validate_audit_report(report: str) -> tuple[bool, str]:
    try:
        cleaned = str(report or "").strip()
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\s*```$", "", cleaned).strip()
        value = json.loads(cleaned)
    except (TypeError, json.JSONDecodeError) as error:
        return False, f"report non e' JSON valido: {error}"
    if not isinstance(value, dict) or value.get("schema_version") != "audit-report-v1":
        return False, "schema_version deve essere audit-report-v1"
    for field in ("sections_examined", "sampling", "findings", "priority_pages"):
        if not isinstance(value.get(field), list) or not value[field]:
            return False, f"{field} deve essere un array non vuoto"
    ratings = value.get("ratings")
    required_ratings = ("readability", "clarity", "voice_authenticity", "cross_section_coherence")
    if not isinstance(ratings, dict) or any(not isinstance(ratings.get(key), str) or not ratings[key].strip() for key in required_ratings):
        return False, "ratings deve contenere readability, clarity, voice_authenticity e cross_section_coherence"
    if len(value["priority_pages"]) < 5 or any(not isinstance(item, str) or not item.strip() for item in value["priority_pages"]):
        return False, "priority_pages deve contenere almeno cinque percorsi"
    if any(not isinstance(item, dict) or any(not isinstance(item.get(key), str) or not item[key].strip() for key in ("category", "severity", "evidence", "recommendation")) for item in value["findings"]):
        return False, "ogni finding deve contenere category, severity, evidence e recommendation"
    return True, "ok"


TOOLS = [
    {"type": "function", "function": {
        "name": "read_file", "description": "Legge una porzione di file nella work dir o di un context file autorizzato.",
        "parameters": {"type": "object", "properties": {"path": {"type": "string"}, "start_line": {"type": "integer", "minimum": 1}, "max_lines": {"type": "integer", "minimum": 1, "maximum": 120}}, "required": ["path"]}}},
    {"type": "function", "function": {
        "name": "write_file", "description": "Scrive un file completo; non disponibile in modalita audit.",
        "parameters": {"type": "object", "properties": {"path": {"type": "string"}, "content": {"type": "string"}}, "required": ["path", "content"]}}},
    {"type": "function", "function": {
        "name": "run_command", "description": "Esegue un comando whitelistato (pnpm/npx/node/tsc/git/ls/cat).",
        "parameters": {"type": "object", "properties": {"command": {"type": "string"}}, "required": ["command"]}}},
    {"type": "function", "function": {
        "name": "run_tests", "description": "Esegue il test-gate del task e ritorna pass/fail.",
        "parameters": {"type": "object", "properties": {}}}},
    {"type": "function", "function": {
        "name": "task_done", "description": "Dichiara il task finito; in audit includi il report nel campo report.",
        "parameters": {"type": "object", "properties": {"report": {"type": "string", "description": "JSON audit-report-v1 completo"}}, "required": ["report"]}}},
]

DISPATCH = {
    "read_file": lambda a: tool_read_file(a.get("path", ""), a.get("start_line", 1), a.get("max_lines", 120)),
    "write_file": lambda a: tool_write_file(a.get("path", ""), a.get("content", "")),
    "run_command": lambda a: tool_run_command(a.get("command", "")),
    "run_tests": lambda a: tool_run_tests(),
}


def available_tools():
    tools = [tool for tool in TOOLS if not (READ_ONLY and tool["function"]["name"] == "write_file")]
    if READ_ONLY and AUDIT_EVIDENCE_ONLY:
        return [tool for tool in tools if tool["function"]["name"] == "task_done"]
    closing_phase = READ_CALLS >= AUDIT_READ_LIMIT or CURRENT_ITERATION >= max(1, MAX_ITER - 2)
    if READ_ONLY and closing_phase:
        return [tool for tool in tools if tool["function"]["name"] == "task_done"]
    return tools


def build_system() -> str:
    if os.environ.get("RALPH_SYSTEM_PROMPT"):
        return os.environ["RALPH_SYSTEM_PROMPT"]
    if READ_ONLY:
        if AUDIT_EVIDENCE_ONLY:
            return (
                "/no_think\n"
                "Sei un report writer per un audit read-only. Usa esclusivamente le evidenze gia' fornite nel task. "
                "Non usare tool. Restituisci subito esclusivamente un JSON audit-report-v1 compatto e valido, senza Markdown, spiegazioni o testo introduttivo."
            )
        return (
            "/no_think\n"
            "Sei un revisore editoriale e tecnico in modalita AUDIT READ-ONLY.\n"
            "Non usare write_file: e' bloccato. Usa read_file a porzioni, indicando start_line e max_lines per file lunghi.\n"
            "Prima leggi index.html e sitemap nel workspace; solo dopo campiona le pagine target. Usa i context file autorizzati come rubric mirata, non leggerli dall'inizio alla fine.\n"
            "Non eseguire comandi per esplorare il sistema: usa read_file sui percorsi osservati. Non ripetere lo stesso tool senza nuova evidenza.\n"
            f"Dopo {AUDIT_READ_LIMIT} chiamate di lettura al massimo, entra nella fase di chiusura: non leggere altro e chiama task_done con un JSON completo nel campo report.\n"
            f"Modalita report: {AUDIT_REPORT_MODE}; usa JSON compatto, senza spiegazioni ripetute e con evidenze brevi ma concrete.\n"
            "Non usare Markdown fence nel campo report: invia JSON puro.\n"
            "Il JSON deve avere schema_version audit-report-v1, arrays non vuoti sections_examined, sampling, findings e priority_pages, ratings con readability/clarity/voice_authenticity/cross_section_coherence, almeno 5 priority_pages e findings con category/severity/evidence/recommendation."
        )
    return (
        "/no_think\n"
        "Sei un agente di coding TypeScript senior. Usa SOLO i tool forniti.\n"
        "Flusso: leggi il contesto, poi write_file col file target COMPLETO, poi run_tests.\n"
        "Se il test e' rosso, leggi l'errore e ri-scrivi il file. Quando il test e' verde chiama task_done.\n"
        "Rispetta firma, casi ed errori del test. Niente prosa."
    )


def build_user() -> str:
    parts = ["=== TASK ===\n"]
    prd = Path(os.environ.get("RALPH_PRD_PATH", Path(__file__).parent / "prd.json"))
    if prd.exists():
        parts.append(prd.read_text(encoding="utf-8"))
    parts.append("\n\n=== FILE NEL REPO (contesto) ===\n")
    if CONTEXT_FILES:
        parts.append("Context file autorizzati (leggili con read_file a porzioni):\n")
        parts.extend(f"- {f}\n" for f in CONTEXT_FILES)
    files_to_inline = ([TARGET_FILE] if TARGET_FILE and not READ_ONLY else []) + ([] if READ_ONLY else CONTEXT_FILES)
    for f in files_to_inline:
        if not f:
            continue
        try:
            p = _resolve_read_path(f)
            if p.exists():
                parts.append(f"--- {f} ---\n{p.read_text(encoding='utf-8')[:8000]}\n\n")
            else:
                parts.append(f"--- {f} (DA CREARE) ---\n\n")
        except Exception as e:
            parts.append(f"--- {f} (errore: {e}) ---\n\n")
    if TARGET_FILE and not READ_ONLY:
        parts.append(f"\nFile target da creare/aggiornare: {TARGET_FILE}\n")
    return "".join(parts)


def chat(messages: list) -> dict:
    payload = {
        "model": model_id(), "messages": messages, "tools": available_tools(),
        # Force the first audit action to be a tool call, then force closure
        # when the configured read/iteration boundary is reached.
        "tool_choice": "required" if READ_ONLY and (not TOOL_CALLS_SEEN or READ_CALLS >= AUDIT_READ_LIMIT or CURRENT_ITERATION >= max(1, MAX_ITER - 2)) else "auto",
        "temperature": 0.2, "max_tokens": MAX_TOKENS, "stream": False,
        "chat_template_kwargs": {"enable_thinking": False},
    }
    if AUDIT_EVIDENCE_ONLY:
        payload.pop("tools", None)
        payload.pop("tool_choice", None)
    r = requests.post(f"{BASE_URL}/chat/completions", json=payload, timeout=HTTP_TIMEOUT)
    r.raise_for_status()
    return r.json()["choices"][0]["message"]


def probe() -> int:
    """Run one representative tool-use request without executing any tool."""
    prompt = os.environ.get(
        "RALPH_PROBE_PROMPT",
        "Usa read_file per leggere index.html dalla work dir, poi fermati.",
    )
    try:
        message = chat([{"role": "system", "content": build_system()}, {"role": "user", "content": prompt}])
        calls = message.get("tool_calls") or []
        print(json.dumps({
            "mode": TASK_MODE,
            "tool_call": bool(calls),
            "tool": calls[0].get("function", {}).get("name") if calls else None,
            "content": (message.get("content") or "")[:500],
        }, ensure_ascii=False))
        return 0 if calls else 1
    except Exception as error:
        print(json.dumps({"mode": TASK_MODE, "tool_call": False, "error": str(error)}, ensure_ascii=False))
        return 1


def main() -> int:
    global TOOL_CALLS_SEEN, LAST_TOOL_BATCH, READ_CALLS, CURRENT_ITERATION
    TOOL_CALLS_SEEN = False
    LAST_TOOL_BATCH = None
    READ_CALLS = 0
    CURRENT_ITERATION = 0
    print(f"[ralph_agent] base={BASE_URL} model={model_id()} work={WORK_DIR}")
    print(f"[ralph_agent] target={TARGET_FILE} test='{TEST_COMMAND}'")
    messages = [
        {"role": "system", "content": build_system()},
        {"role": "user", "content": build_user()},
    ]

    for it in range(1, MAX_ITER + 1):
        CURRENT_ITERATION = it
        print(f"\n===== ITERAZIONE {it}/{MAX_ITER} =====")
        try:
            msg = chat(messages)
        except Exception as e:
            print(f"  errore chat: {e}")
            if AUDIT_EVIDENCE_ONLY:
                print("\n=== AUDIT FALLITO (evidence-only: errore al primo tentativo) ===")
                return 1
            messages.append({"role": "user", "content": "La chiamata e' fallita; riprova usando i tool."})
            continue

        tool_calls = msg.get("tool_calls") or []
        # Riaccoda il messaggio assistant (con eventuali tool_calls) prima dei result.
        messages.append({"role": "assistant", "content": msg.get("content") or "", "tool_calls": tool_calls} if tool_calls else {"role": "assistant", "content": msg.get("content") or ""})

        if not tool_calls:
            content = (msg.get("content") or "").strip()
            print(f"  (nessun tool_call) content: {content[:200]}")
            if READ_ONLY and AUDIT_EVIDENCE_ONLY:
                valid, validation = validate_audit_report(content)
                if valid:
                    print(f"AUDIT_REPORT_JSON={content}")
                    print("\n=== TASK COMPLETATO (audit-report-v1 valido) ===")
                    return 0
                print(f"  AUDIT REPORT INVALIDO: {validation}")
                if AUDIT_EVIDENCE_ONLY:
                    print(f"AUDIT_INVALID_JSON={content}")
                    print("\n=== AUDIT FALLITO (evidence-only: output non conforme al primo tentativo) ===")
                    return 1
                messages.append({"role": "user", "content": "Restituisci esclusivamente un JSON audit-report-v1 valido, senza Markdown, spiegazioni o testo introduttivo."})
                continue
            if READ_ONLY:
                messages.append({"role": "user", "content": "Non hai usato un tool. In audit usa read_file per esaminare index.html, sitemap o una pagina target; poi, quando hai evidenze sufficienti, usa task_done con JSON audit-report-v1."})
            else:
                messages.append({"role": "user", "content": "Non hai usato un tool. Usa write_file per scrivere il file target, poi run_tests."})
            continue

        done_requested = False
        done_report = ""
        batch_signature = [(tc.get("function", {}).get("name"), tc.get("function", {}).get("arguments", "")) for tc in tool_calls]
        repeated_batch = batch_signature == LAST_TOOL_BATCH
        LAST_TOOL_BATCH = batch_signature
        TOOL_CALLS_SEEN = True
        for tc in tool_calls:
            name = tc["function"]["name"]
            try:
                args = json.loads(tc["function"].get("arguments") or "{}")
            except Exception:
                args = {}
            if name == "task_done":
                done_requested = True
                done_report = args.get("report", "")
                if READ_ONLY:
                    valid, validation = validate_audit_report(done_report)
                    if not valid:
                        done_requested = False
                        result = f"AUDIT REPORT INVALIDO: {validation}. Correggi e richiama task_done con JSON audit-report-v1 completo."
                    else:
                        result = "ricevuto audit-report-v1 valido; verifico il test-gate"
                else:
                    result = "ricevuto task_done; verifico il test-gate"
            else:
                handler = DISPATCH.get(name)
                result = handler(args) if handler else f"tool sconosciuto: {name}"
                if name == "read_file":
                    READ_CALLS += 1
            print(f"  tool: {name}({list(args)[:3]}) -> {str(result)[:160]}")
            messages.append({"role": "tool", "tool_call_id": tc.get("id", name), "content": str(result)})

        if READ_ONLY and repeated_batch:
            messages.append({"role": "user", "content": "Stai ripetendo esattamente lo stesso tool. Non ripetere il comando: usa read_file su una nuova evidenza oppure chiama task_done con il report audit-report-v1."})

        # Verify-gate: criterio reale di completamento.
        wrote = any(tc["function"]["name"] == "write_file" for tc in tool_calls)
        if done_requested and done_report:
            print(f"\n=== REPORT TASK ===\n{done_report}\n")
        completion_requested = done_requested or (
            not READ_ONLY and (wrote or any(tc["function"]["name"] == "run_tests" for tc in tool_calls))
        )
        if completion_requested:
            green, out = verify_gate()
            print(f"  VERIFY-GATE: {'PASS' if green else 'FAIL'}")
            if green:
                print("\n=== TASK COMPLETATO (verify-gate verde) ===")
                return 0
            # Feedback dell'errore al modello per il giro successivo.
            messages.append({"role": "user", "content": f"VERIFY-GATE FAIL. Output:\n{out[-2000:]}\nCorreggi il file target e riprova."})

    print("\n=== LIMITE ITERAZIONI RAGGIUNTO (task non completato) ===")
    return 1


if __name__ == "__main__":
    sys.exit(probe() if "--probe" in sys.argv[1:] else main())
