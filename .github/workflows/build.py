"""Build only the offline Windows console application."""

from pathlib import Path

import PyInstaller.__main__

ROOT = Path(__file__).resolve().parents[2]

if __name__ == "__main__":
    PyInstaller.__main__.run(
        [
            str(ROOT / "main.py"),
            "--name=argus-inspect",
            "--console",
            "--onefile",
            "--paths",
            str(ROOT / "src"),
            "--distpath",
            str(ROOT / "dist"),
        ]
    )
