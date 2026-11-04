"""The QR encoder, checked against OpenCV's decoders (two of them: the basic one has blind spots)."""
import os as _os
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
HERE = _os.path.dirname(_os.path.abspath(__file__))
os = _os
import random, sys
import numpy as np, cv2
sys.path.insert(0, ROOT)
import tapedeck as t
def render(m, scale, quiet=4):
    size = len(m); img = np.full(((size + 2 * quiet) * scale,) * 2, 255, np.uint8)
    for y, row in enumerate(m):
        for x, d in enumerate(row):
            if d: img[(y+quiet)*scale:(y+quiet+1)*scale, (x+quiet)*scale:(x+quiet+1)*scale] = 0
    return img
detectors = (cv2.QRCodeDetector(), cv2.QRCodeDetectorAruco())
decodes = lambda m, text: any(d.detectAndDecode(render(m, s))[0] == text for d in detectors for s in (4, 6))
rng = random.Random(3)
chars = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_:/?=&."
for level in "ML":
    for version in (1, 2, 6, 7, 9, 10, 14, 20, 27, 33, 40):
        n = t._qr_data_codewords(version, level) - (2 if version < 10 else 3)
        text = "".join(rng.choice(chars) for _ in range(n))
        m = t.qr_matrix(text, level)
        assert len(m) == version * 4 + 17, (level, version, len(m))
        assert decodes(m, text), (level, version)
for mask in range(8):
    link = "http://192.168.1.23:48213/t/" + "".join(rng.choice(chars[:62]) for _ in range(16))
    assert decodes(t.qr_matrix(link, "M", mask=mask), link), mask
assert decodes(t.qr_matrix("Café ☕ 東京 🎵"), "Café ☕ 東京 🎵")
try:
    t.qr_matrix("x" * 3000); raise AssertionError("should refuse")
except ValueError:
    pass
print("QR: 22 versions and levels filled to capacity, all 8 masks, Unicode and the size limit: ok")
