"""
End-to-end test: run the whole plugin on tests/fixtures/testboard with every
step turned on, then check every output against what it must contain.

Needs KiCad's kicad-cli (KiCad 10), and poppler's pdfinfo/pdftotext. iBOM is
checked when InteractiveHtmlBom is found (IBOM_SCRIPT, or the usual plugin
folders).

Without KiCad these tests are skipped - unless REQUIRE_E2E=1 is set, as the
release workflow does, and then missing tools are a failure. A release can
never be built without this test having run.

The design (see tests/fixtures/make_testboard.py):
  R1-R3 fitted (one BOM line, written as a range)   R4 DNP everywhere
  R5 fitted, has a field named "DNP"                R6 DNP on the board only
  R7 excluded from BOM, still placed                C1 C2 fitted
  C3 DNP in the schematic only                      fab note on User.Drawings
"""

import glob
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "plugins"))

import kicad_release as k  # noqa: E402
from lzstring import decompress_from_base64  # noqa: E402

FIXTURE = os.path.join(HERE, "fixtures", "testboard")
BASE = "testboard_A"
NOTE = "TESTNOTE-4417"

FITTED = {"R1", "R2", "R3", "R5", "C1", "C2"}          # in every BOM
PLACED = FITTED | {"R7"}                                  # in the positions file
DNP = {"R4", "R6", "C3"}                                  # in no BOM, not placed

EXPECTED_BOM = (
    '"Comment","Designator","Footprint","Quantity","MPN"\n'
    '"1uF","C1,C2","Capacitor_SMD:C_0805_2012Metric","2","CL21B105KAFNNNE"\n'
    '"10k","R1-R3","Resistor_SMD:R_0603_1608Metric","3","RC0603FR-0710KL"\n'
    '"4k7","R5","Resistor_SMD:R_0603_1608Metric","1","RC0603FR-074K7L"\n'
)

# Same format as 1.1.0 wrote: unquoted, Windows line endings.
EXPECTED_POSITIONS = (
    "Designator,Comment,Footprint,Mid X,Mid Y,Rotation,Layer\r\n"
    "C1,1uF,C_0805_2012Metric,143.000000,-118.000000,0.000000,Top\r\n"
    "C2,1uF,C_0805_2012Metric,148.000000,-110.000000,0.000000,Top\r\n"
    "R1,10k,R_0603_1608Metric,108.000000,-110.000000,0.000000,Top\r\n"
    "R2,10k,R_0603_1608Metric,113.000000,-118.000000,0.000000,Top\r\n"
    "R3,10k,R_0603_1608Metric,118.000000,-110.000000,0.000000,Top\r\n"
    "R5,4k7,R_0603_1608Metric,128.000000,-110.000000,0.000000,Top\r\n"
    "R7,100R,R_0603_1608Metric,138.000000,-110.000000,0.000000,Top\r\n"
)

EXPECTED_MFG_ZIP = {f"{BASE}_BOM.csv", f"{BASE}_Positions.csv", f"{BASE}_Gerbers.zip",
                    f"{BASE}_PCB.pdf"}

EXPECTED_GERBERS = {
    "testboard-F_Cu.gtl", "testboard-F_Mask.gts", "testboard-F_Paste.gtp",
    "testboard-F_Silkscreen.gto", "testboard-F_Fab.gbr", "testboard-Edge_Cuts.gm1",
    "testboard-PTH.drl", "testboard-NPTH.drl", "testboard-PTH-drl_map.gbr",
    "testboard-NPTH-drl_map.gbr", "testboard-job.gbrjob",
}

PCB_PDF_LAYERS = ["F.Cu", "B.Cu", "F.Silkscreen", "B.Silkscreen", "F.Fab", "B.Fab",
                  "Dwgs.User"]

ALL_STEPS = [key for key, _ in k.STEP_ORDER]


def _require() -> bool:
    return os.environ.get("REQUIRE_E2E") == "1"


def _ibom_script():
    env = os.environ.get("IBOM_SCRIPT")
    if env and os.path.isfile(env):
        return env
    found = k.find_ibom_candidates(None, None)
    return found[0] if found else None


def _missing_tools() -> list:
    return [t for t in ("kicad-cli", "pdfinfo", "pdftotext") if not shutil.which(t)]


class EndToEnd(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        missing = _missing_tools()
        if missing:
            msg = "end-to-end test needs " + ", ".join(missing)
            if _require():
                raise RuntimeError(msg + " (REQUIRE_E2E=1)")
            raise unittest.SkipTest(msg)
        cls.ibom = _ibom_script()
        if not cls.ibom and _require():
            raise RuntimeError("InteractiveHtmlBom not found; set IBOM_SCRIPT (REQUIRE_E2E=1)")

        cls.tmp = tempfile.mkdtemp(prefix="board_release_e2e_")
        proj = os.path.join(cls.tmp, "proj")
        shutil.copytree(FIXTURE, proj)
        cfg = {"steps": {s: True for s in ALL_STEPS}, "open_folder_when_done": False}
        if cls.ibom:
            cfg["ibom_script"] = cls.ibom
        else:
            cfg["steps"]["ibom"] = False
        with open(os.path.join(proj, k.CONFIG_BASENAME), "w") as fh:
            json.dump(cfg, fh)

        home = os.path.join(cls.tmp, "home")        # keep the user's own config out
        os.makedirs(home)
        env = dict(os.environ, HOME=home, XDG_CONFIG_HOME=os.path.join(home, ".config"),
                   APPDATA=home, INTERACTIVE_HTML_BOM_NO_DISPLAY="1")
        r = subprocess.run([sys.executable, os.path.join(ROOT, "plugins", "kicad_release.py"),
                            "testboard.kicad_pro", "-y", "--no-open"],
                           cwd=proj, env=env, capture_output=True, text=True, timeout=900)
        cls.log = r.stdout + r.stderr
        cls.exit_code = r.returncode
        cls.out = os.path.join(proj, "archive", "A")

    @classmethod
    def tearDownClass(cls):
        if getattr(cls, "tmp", None):
            shutil.rmtree(cls.tmp, ignore_errors=True)

    # ------------------------------------------------------------ helpers #

    def path(self, sub, name):
        p = os.path.join(self.out, sub, name)
        self.assertTrue(os.path.isfile(p), f"missing output {sub}/{name}\n\n{self.log[-3000:]}")
        return p

    def text(self, sub, name):
        with open(self.path(sub, name), newline="", encoding="utf-8") as fh:
            return fh.read()

    # -------------------------------------------------------------- tests #

    def test_00_every_step_succeeded(self):
        self.assertEqual(self.exit_code, 0, self.log[-4000:])
        self.assertNotIn("✗", self.log, self.log[-4000:])
        self.assertNotIn("WARNING", self.log)

    def test_bom_csv_exact(self):
        self.assertEqual(self.text("02_Manufacturing", f"{BASE}_BOM.csv"), EXPECTED_BOM)

    def test_positions_csv_exact(self):
        self.assertEqual(self.text("02_Manufacturing", f"{BASE}_Positions.csv"),
                         EXPECTED_POSITIONS)

    def test_manufacturing_zip_contents(self):
        mfg = os.path.join(self.out, "02_Manufacturing")
        with zipfile.ZipFile(self.path("02_Manufacturing", f"{BASE}_Manufacturing.zip")) as z:
            self.assertEqual(set(z.namelist()), EXPECTED_MFG_ZIP)
            # every file in the zip is the same as the file next to it
            for name in z.namelist():
                with open(os.path.join(mfg, name), "rb") as fh:
                    self.assertEqual(z.read(name), fh.read(), name)

    def test_gerber_zip_contents(self):
        with zipfile.ZipFile(self.path("02_Manufacturing", f"{BASE}_Gerbers.zip")) as z:
            self.assertEqual(set(z.namelist()), EXPECTED_GERBERS)
            for name in z.namelist():
                self.assertGreater(len(z.read(name)), 0, name)

    def test_board_pdf_pages_and_note(self):
        pdf = self.path("01_Documentation", f"{BASE}_PCB.pdf")
        info = subprocess.run(["pdfinfo", pdf], capture_output=True, text=True).stdout
        self.assertRegex(info, rf"Pages:\s+{len(PCB_PDF_LAYERS)}\b")
        self.assertIn("--layers " + ",".join(PCB_PDF_LAYERS), self.log)
        self.assertIn("--common-layers Edge.Cuts", self.log)
        last = subprocess.run(["pdftotext", "-f", str(len(PCB_PDF_LAYERS)), "-l",
                               str(len(PCB_PDF_LAYERS)), pdf, "-"],
                              capture_output=True, text=True).stdout
        self.assertIn(NOTE, last, "fab note missing from the User.Drawings page")

    def test_board_pdf_in_manufacturing_is_same_file(self):
        with open(self.path("01_Documentation", f"{BASE}_PCB.pdf"), "rb") as a, \
                open(self.path("02_Manufacturing", f"{BASE}_PCB.pdf"), "rb") as b:
            self.assertEqual(a.read(), b.read())

    def test_schematic_pdf(self):
        pdf = self.path("01_Documentation", f"{BASE}_Schematic.pdf")
        txt = subprocess.run(["pdftotext", pdf, "-"], capture_output=True, text=True).stdout
        for ref in FITTED | DNP:
            self.assertIn(ref, txt)

    def test_assembly_bom_html(self):
        html = self.text("03_Assembly_BOM", f"{BASE}_AssemblyBOM.html")
        refs = set()
        for row in re.findall(r"data-refs='(\[[^']*\])'", html):
            refs |= set(json.loads(row))
        self.assertEqual(refs, FITTED)

    def test_ibom_html(self):
        if not self.ibom:
            self.skipTest("InteractiveHtmlBom not installed")
        html = self.text("03_Assembly_BOM", f"{BASE}_iBOM.html")
        data = re.search(r'decompressFromBase64\("([^"]+)"\)', html).group(1)
        pcb = json.loads(decompress_from_base64(data))
        names = [f["ref"] for f in pcb["footprints"]]
        in_bom = {names[i] for group in pcb["bom"]["both"] for _, i in group}
        # R6 is DNP on the board only; iBOM reads DNP from the schematic, so
        # it shows R6 fitted and the log says so. Everything else must match.
        self.assertEqual(in_bom, FITTED | {"R6"})
        self.assertIn("iBOM shows them fitted: R6", self.log)
        mpns = {v[-1] for v in pcb["bom"]["fields"].values()}
        self.assertIn("RC0603FR-0710KL", mpns, "part numbers missing from iBOM")

    def test_reports_step_and_source(self):
        self.path("04_Reports", f"{BASE}_ERC.rpt")
        self.path("04_Reports", f"{BASE}_DRC.rpt")
        self.path("06_3D", f"{BASE}.step")
        with zipfile.ZipFile(self.path("05_Source", f"{BASE}_source.zip")) as z:
            names = {os.path.basename(n) for n in z.namelist()}
        for ext in (".kicad_pro", ".kicad_sch", ".kicad_pcb"):
            self.assertIn("testboard" + ext, names)

    def test_manifest_lists_every_file(self):
        with open(os.path.join(self.out, "release_manifest.json"), encoding="utf-8") as fh:
            manifest = json.load(fh)
        listed = {os.path.normpath(f["path"]) for f in manifest["files"]}
        on_disk = {os.path.relpath(p, self.out) for p in glob.glob(
            os.path.join(self.out, "*", "*"))}
        self.assertEqual(on_disk - listed, set())


if __name__ == "__main__":
    unittest.main()
