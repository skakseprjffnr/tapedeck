"""Every check for Tapedeck: python tests/run.py

The desktop suites run against tests/stubs, stand-ins for PySide6, so no Qt or display is needed.
The rest look over the Android sources, the Windows build files and the phone app's icons, and
simulate the phone's piece downloads and song sources. Only test_qr needs extra packages
(numpy, opencv-python-headless), to read the QR codes Tapedeck draws.
"""
import os
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
HELPERS = {"test_v8_helpers.py"}  # imported by the suites, not run on their own
CHECKS = ["check_android.py", "check_windows_build.py", "check_icons.py", "sim_chunked.py", "sim_sources.py"]


def main() -> int:
    scripts = [path for path in sorted(HERE.glob("test_*.py")) if path.name not in HELPERS]
    scripts += [HERE / name for name in CHECKS]
    env = dict(os.environ, PYTHONPATH=str(HERE / "stubs"), PYTHONDONTWRITEBYTECODE="1")
    failed = []
    for script in scripts:
        started = time.monotonic()
        result = subprocess.run([sys.executable, str(script)], env=env, cwd=HERE,
                                capture_output=True, text=True)
        took = time.monotonic() - started
        print(f"{'ok  ' if result.returncode == 0 else 'FAIL'} {script.name:28} {took:5.1f} s")
        if result.returncode != 0:
            failed.append(script.name)
            print(result.stdout[-3000:] + result.stderr[-3000:])
    print(f"\n{len(failed)} of {len(scripts)} failed: {', '.join(failed)}" if failed
          else f"\nAll {len(scripts)} passed.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
