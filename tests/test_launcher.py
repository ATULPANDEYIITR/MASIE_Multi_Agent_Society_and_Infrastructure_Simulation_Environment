import tempfile
import unittest
from pathlib import Path

import main


class LauncherTests(unittest.TestCase):
    def test_finds_single_configuration_binary(self):
        with tempfile.TemporaryDirectory() as directory:
            build_dir = Path(directory)
            executable = build_dir / "masie"
            executable.write_text("binary placeholder", encoding="utf-8")
            self.assertEqual(main.find_executable(build_dir), executable)

    def test_finds_multi_configuration_binary(self):
        with tempfile.TemporaryDirectory() as directory:
            build_dir = Path(directory)
            nested = build_dir / "Release"
            nested.mkdir()
            executable = nested / "masie.exe"
            executable.write_text("binary placeholder", encoding="utf-8")
            self.assertEqual(main.find_executable(build_dir), executable)

    def test_returns_none_when_binary_is_missing(self):
        with tempfile.TemporaryDirectory() as directory:
            self.assertIsNone(main.find_executable(Path(directory)))


if __name__ == "__main__":
    unittest.main()
