import cv2, numpy as np
from pathlib import Path
src = Path(r"D:\repos\apcore\packages\api\test-fixtures")
out = Path(r"C:\temp\claude\s\949873792436\scratchpad\vision\pad")
for name in ["benchmark-sgam.jpg", "benchmark-fiorucci.jpg"]:
    img = cv2.imread(str(src / name))
    h, w = img.shape[:2]
    py, px = int(0.25 * h), int(0.25 * w)
    canvas = np.full((h + 2 * py, w + 2 * px, 3), 255, dtype=np.uint8)
    canvas[py:py + h, px:px + w] = img
    cv2.imwrite(str(out / name), canvas, [cv2.IMWRITE_JPEG_QUALITY, 95])
    print(name, canvas.shape[1], "x", canvas.shape[0])
