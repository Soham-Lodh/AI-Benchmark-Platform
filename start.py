"""Local, cross-platform bootstrap with an isolated Python environment."""

import os, sys, subprocess, shutil, venv, hashlib
from pathlib import Path

root = Path(__file__).resolve().parent
os.chdir(root)


def run(*args):
    subprocess.run(list(map(str, args)), check=True)


def main():
    if sys.version_info[:2] < (3, 12):
        raise SystemExit("Use Python 3.12 or newer. Python 3.12 is tested.")
    env = root / ".venv"
    py = env / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if not py.exists():
        venv.EnvBuilder(with_pip=True).create(env)
    marker = env / "modelbench.inputs"
    checksum = hashlib.sha256(
        b"".join(
            Path(p).read_bytes()
            for p in ["requirements.txt", "package.json", "package-lock.json"]
        )
    ).hexdigest()
    if (
        "--rebuild" in sys.argv
        or not marker.exists()
        or marker.read_text() != checksum
        or not Path("dist/index.html").is_file()
    ):
        npm = shutil.which("npm.cmd" if os.name == "nt" else "npm")
        if not npm:
            raise SystemExit(
                "Install Node.js 22.13+ with npm and restart this terminal."
            )
        run(py, "-m", "pip", "install", "-r", "requirements.txt")
        run(npm, "ci", "--no-audit", "--no-fund")
        run(py, "-m", "scripts.samples")
        run(npm, "run", "build")
        marker.write_text(checksum)
    if "--build-only" in sys.argv:
        return
    print("Open http://127.0.0.1:8000  |  Stop with Ctrl+C", flush=True)
    try:
        run(
            py,
            "-m",
            "uvicorn",
            "backend.main:app",
            "--host",
            "127.0.0.1",
            "--port",
            "8000",
            "--workers",
            "1",
            "--no-access-log",
        )
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
