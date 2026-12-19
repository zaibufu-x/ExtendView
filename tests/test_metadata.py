"""Release metadata consistency checks (version, license, docs)."""

import re
import unittest
from pathlib import Path

import extendview

ROOT = Path(__file__).resolve().parent.parent


class MetadataTests(unittest.TestCase):
    def test_version_is_consistent_everywhere(self):
        version = extendview.__version__
        self.assertRegex(version, r"^\d+\.\d+\.\d+$")

        pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
        match = re.search(r'^version\s*=\s*"([^"]+)"', pyproject, re.MULTILINE)
        self.assertIsNotNone(match)
        self.assertEqual(match.group(1), version)

        info = (ROOT / "extendview" / "version_info.txt").read_text(encoding="utf-8")
        numbers = [int(part) for part in version.split(".")]
        while len(numbers) < 4:
            numbers.append(0)
        tuple_text = "(" + ", ".join(str(n) for n in numbers) + ")"
        self.assertIn(f"filevers={tuple_text}", info)
        self.assertIn(f"prodvers={tuple_text}", info)
        self.assertIn(f'StringStruct("FileVersion", "{version}")', info)
        self.assertIn(f'StringStruct("ProductVersion", "{version}")', info)

    def test_license_is_mit_and_declared(self):
        license_text = (ROOT / "LICENSE").read_text(encoding="utf-8")
        self.assertIn("MIT License", license_text)
        self.assertIn("Copyright (c) 2026 topleft", license_text)

        pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
        self.assertIn('license = "MIT"', pyproject)
        self.assertIn('license-files = ["LICENSE"]', pyproject)

    def test_release_documents_exist(self):
        for name in ("README.md", "CHANGELOG.md", "RELEASING.md", "LICENSE", "build_exe.bat"):
            self.assertTrue((ROOT / name).is_file(), name)
        changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
        self.assertIn(f"## [{extendview.__version__}]", changelog)

    def test_imported_metadata_does_not_require_third_party_packages(self):
        # Runtime dependencies must stay empty: the app is standard-library only.
        pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
        self.assertNotIn("dependencies =", pyproject)


if __name__ == "__main__":
    unittest.main()
