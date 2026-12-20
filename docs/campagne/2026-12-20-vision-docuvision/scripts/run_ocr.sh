#!/bin/bash
# Bench OCR docuvision: PaddleOCR-VL, poi LightOnOCR-1B, con il python del venv GPU.
cd /c/temp/claude/s/949873792436/scratchpad/vision
PY=/d/repos/docuvision/.venv-gpu/Scripts/python.exe
$PY ocr_bench.py paddle > ocr_paddle.log 2>&1
$PY ocr_bench.py lighton > ocr_lighton.log 2>&1
echo OCRDONE > ocr_done.txt
