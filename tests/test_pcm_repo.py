"""
Tests for pcm_repo.py, the KiCad Plugin and Content Manager repository that
lets users add Board Release once and get every update.

The files are checked against the schema KiCad itself ships, so the
repository is one KiCad will accept. That needs KiCad and the jsonschema
module; without them the schema test is skipped, unless REQUIRE_E2E=1.
"""

import hashlib
import io
import json
import os
import sys
import tempfile
import unittest
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import pcm_repo  # noqa: E402

REPO = "camonan/KiCad-board-release"
ICON = b"\x89PNG fake icon"


def package_zip(folder: str, version: str) -> str:
    with open(os.path.join(ROOT, "metadata.json"), encoding="utf-8") as fh:
        meta = json.load(fh)
    meta["versions"] = [{"version": version, "status": "stable", "kicad_version": "8.0"}]
    path = os.path.join(folder, f"BoardRelease-{version}-pcm.zip")
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("metadata.json", json.dumps(meta))
        z.writestr("plugins/kicad_release.py", "x" * 1000)
        z.writestr("resources/icon.png", ICON)
    return path


class PcmRepo(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.out = os.path.join(self.tmp, "repo")
        self.zips = [package_zip(self.tmp, v) for v in ("1.1.0", "1.2.1", "1.10.0")]
        self.result = pcm_repo.build(self.zips, REPO, self.out)
        self.pkg = self.result["packages"]["packages"][0]

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_every_version_newest_first(self):
        self.assertEqual([v["version"] for v in self.pkg["versions"]],
                         ["1.10.0", "1.2.1", "1.1.0"])

    def test_download_details_match_the_zips(self):
        for v in self.pkg["versions"]:
            path = os.path.join(self.tmp, f"BoardRelease-{v['version']}-pcm.zip")
            with open(path, "rb") as fh:
                blob = fh.read()
            self.assertEqual(v["download_url"],
                             f"https://github.com/{REPO}/releases/download/"
                             f"v{v['version']}/BoardRelease-{v['version']}-pcm.zip")
            self.assertEqual(v["download_sha256"], hashlib.sha256(blob).hexdigest())
            self.assertEqual(v["download_size"], len(blob))
            self.assertEqual(v["install_size"], len(ICON) + 1000 + len(
                zipfile.ZipFile(path).read("metadata.json")))

    def test_repository_points_at_latest_release(self):
        repo = self.result["repository"]
        for key, name in (("packages", "packages.json"), ("resources", "resources.zip")):
            self.assertEqual(repo[key]["url"],
                             f"https://github.com/{REPO}/releases/latest/download/{name}")
            with open(os.path.join(self.out, name), "rb") as fh:
                self.assertEqual(repo[key]["sha256"], hashlib.sha256(fh.read()).hexdigest())

    def test_icon_in_resources(self):
        with zipfile.ZipFile(os.path.join(self.out, "resources.zip")) as z:
            self.assertEqual(z.read(f"{self.pkg['identifier']}/icon.png"), ICON)

    def test_package_entry_has_no_archive_only_fields(self):
        self.assertNotIn("$schema", self.pkg)

    def test_real_metadata_builds(self):
        # the metadata.json actually shipped must work in the repository
        with open(os.path.join(ROOT, "metadata.json"), encoding="utf-8") as fh:
            meta = json.load(fh)
        self.assertEqual(self.pkg["identifier"], meta["identifier"])

    def test_valid_for_kicad(self):
        try:
            import jsonschema  # noqa: F401
            pcm_repo.validate(self.out)
        except (ImportError, FileNotFoundError) as e:
            if os.environ.get("REQUIRE_E2E") == "1":
                raise
            self.skipTest(f"cannot check against KiCad's schema: {e}")

    def test_duplicate_version_refused(self):
        with self.assertRaises(SystemExit):
            pcm_repo.build([self.zips[0], self.zips[0]], REPO, self.out)


if __name__ == "__main__":
    unittest.main()
