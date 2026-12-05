import concurrent.futures
import hashlib
import pathlib
import re
import shutil
import subprocess
import time

folder = pathlib.Path("E:/models/Qwen4-35B-A3B")
name = "Qwen4-35B-A3B-ik_llama-IQ4_KS.gguf"
final = folder / name
prefix = folder / (name + ".partial")
url = "https://huggingface.co/ji-farthing/Qwen4-35B-A3B-ik-llama-GGUF/resolve/86d65c3/" + name
total = 43005071648
expected = "bec987b852e37a34c97f41f03146da07014440b8d6680a5260d36a11560e6077"
start = prefix.stat().st_size
chunk = 512 * 1024**2
parts = folder / f".ranges-{start}"
parts.mkdir(exist_ok=True)
ranges = [(a, min(a + chunk, total) - 1) for a in range(start, total, chunk)]
print(f"Reusing {start:,} bytes and fetching {len(ranges)} ranges", flush=True)

def fetch(bounds):
    first, last = bounds
    part = parts / f"{first:012d}.part"
    headers = part.with_suffix(".headers")
    length = last - first + 1
    marker = part.with_suffix(".validated")
    expected_range = f"bytes {first}-{last}/{total}"
    if not marker.exists() and part.exists():
        if not headers.exists() or expected_range not in headers.read_text(encoding="latin1") or part.stat().st_size > length:
            part.unlink()
    marker.touch()
    fragment = part.with_suffix(".fragment")
    response_headers = part.with_suffix(".response")
    for attempt in range(12):
        done = part.stat().st_size if part.exists() else 0
        if done == length:
            return part
        begin = first + done
        result = subprocess.run(
            ["curl.exe", "--location", "--fail", "--silent", "--show-error",
             "--connect-timeout", "25", "--max-time", "1800",
             "--speed-time", "90", "--speed-limit", "30000",
             "--range", f"{begin}-{last}", "--max-filesize", str(length-done),
             "--dump-header", str(response_headers), "--output", str(fragment), url],
            capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW,
        )
        ranges_received = re.findall(r"^content-range:\s*(.+?)\s*$", response_headers.read_text(encoding="latin1"), re.I | re.M) if response_headers.exists() else []
        if ranges_received == [f"bytes {begin}-{last}/{total}"] and fragment.exists() and 0 < fragment.stat().st_size <= length-done:
            with part.open("ab") as target, fragment.open("rb") as source:
                shutil.copyfileobj(source, target, 8*1024**2)
        fragment.unlink(missing_ok=True)
        if part.exists() and part.stat().st_size == length:
            return part
        time.sleep(min(2**attempt, 30))
    raise RuntimeError(f"Range {first}-{last} failed (curl {result.returncode})")

with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
    jobs = {pool.submit(fetch, bounds): bounds for bounds in ranges}
    fetched = {}
    transferred = start
    for job in concurrent.futures.as_completed(jobs):
        bounds = jobs[job]
        p = job.result()
        fetched[bounds] = p
        transferred += p.stat().st_size
        print(f"{transferred / 1e9:.2f} / {total / 1e9:.2f} GB verified by range", flush=True)

assembled = folder / (name + ".assembled")
digest = hashlib.sha256()
with assembled.open("wb") as target:
    for source in [prefix, *(fetched[bounds] for bounds in ranges)]:
        with source.open("rb") as stream:
            for block in iter(lambda: stream.read(8 * 1024**2), b""):
                target.write(block)
                digest.update(block)
if assembled.stat().st_size != total or digest.hexdigest() != expected:
    raise RuntimeError(f"Hash or size mismatch: {digest.hexdigest()}")
assembled.rename(final)
prefix.unlink()
for item in parts.iterdir():
    item.unlink()
parts.rmdir()
probe = folder / ".range-check"
if probe.exists():
    probe.unlink()
print(f"{final}\n{total} bytes\nSHA256={digest.hexdigest()}", flush=True)

