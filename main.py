"""Cross-platform build-and-run launcher for the MASIE C++ simulator."""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Optional, Sequence

ROOT = Path(__file__).resolve().parent


def find_executable(build_dir: Path, configuration: str = "Release") -> Optional[Path]:
    """Find the simulator binary across single- and multi-configuration generators."""
    names = ("masie.exe", "masie") if sys.platform == "win32" else ("masie", "masie.exe")
    candidates = [build_dir / name for name in names]
    candidates.extend(build_dir / configuration / name for name in names)
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return None


def build_simulator(build_dir: Path, configuration: str) -> Path:
    cmake = shutil.which("cmake")
    if cmake is None:
        raise RuntimeError("CMake was not found. Install CMake 3.20 or newer and retry.")

    subprocess.run(
        [cmake, "-S", str(ROOT), "-B", str(build_dir), f"-DCMAKE_BUILD_TYPE={configuration}"],
        check=True,
    )
    subprocess.run([cmake, "--build", str(build_dir), "--config", configuration, "--parallel"], check=True)

    executable = find_executable(build_dir, configuration)
    if executable is None:
        raise RuntimeError(f"The build completed but the MASIE executable was not found in {build_dir}.")
    return executable


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Build MASIE and forward the remaining arguments to its simulator."
    )
    parser.add_argument("--build-dir", type=Path, default=ROOT / "build", help="CMake build directory")
    parser.add_argument("--config", choices=("Debug", "Release", "RelWithDebInfo"), default="Release")
    launcher_args, simulator_args = parser.parse_known_args(argv)

    try:
        executable = build_simulator(launcher_args.build_dir.resolve(), launcher_args.config)
    except (OSError, RuntimeError, subprocess.CalledProcessError) as error:
        print(f"MASIE launcher error: {error}", file=sys.stderr)
        return 2

    completed = subprocess.run([str(executable), *simulator_args], check=False)
    return completed.returncode


if __name__ == "__main__":
    raise SystemExit(main())
