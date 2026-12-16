"""
Regression tests for the manufacturing outputs.

Run:  python -m unittest discover -s tests
build.py runs these before packaging, so a release cannot be built while
any of them fail.

The DNP tests exist because 1.2.0 shipped a netlist reader that treated
every <property name="dnp"> anywhere inside a part as "do not populate".
KiCad 10 variant overrides (value="0" means FITTED) and user fields named
"DNP" matched, and the fab BOM went from 28 lines to 2.
"""

import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "plugins"))

import kicad_release as k  # noqa: E402


# A KiCad 10 style XML netlist with every way "dnp" can appear.
NETLIST = """<?xml version="1.0" encoding="utf-8"?>
<export version="E">
  <components>
    <comp ref="R1">
      <value>10k</value>
      <property name="Sheetname" value="Root"/>
      <property name="dnp"/>
    </comp>
    <comp ref="R2">
      <value>10k</value>
      <!-- user field called DNP, blank: not a DNP flag -->
      <property name="DNP" value=""/>
    </comp>
    <comp ref="R3">
      <value>10k</value>
      <!-- user field called dnp with a value: still not the flag -->
      <property name="dnp" value="no"/>
    </comp>
    <comp ref="C1">
      <value>1u</value>
      <!-- fitted here, DNP only in a variant -->
      <variants>
        <variant name="Lite"><property name="dnp" value="1"/></variant>
      </variants>
    </comp>
    <comp ref="C2">
      <value>1u</value>
      <property name="dnp"/>
      <!-- DNP in the base design, fitted in a variant -->
      <variants>
        <variant name="Full"><property name="dnp" value="0"/></variant>
      </variants>
    </comp>
    <comp ref="U1">
      <value>NE5532</value>
      <property name="exclude_from_bom"/>
    </comp>
  </components>
</export>
"""

# What kicad-cli writes: everything quoted, ranges for runs of three or more.
BOM = ('"Comment","Designator","Footprint","Quantity","MfrPN"\n'
       '"1uF","C12-C14,C17,C19","C_0805","5","CL21B105KAFNNNE, C0805C105K3RACTU"\n'
       '"10uH","L1,L2","L_Bourns","2","SRP1265A-100M"\n'
       '"10k","R29-R31","R_0603","3","RC0603FR-0710KL"\n'
       '"TPA3118D2DAPR","U1","DAP0032A","1","TPA3118D2DAPR"\n')

POS = ("Designator,Comment,Footprint,Mid X,Mid Y,Rotation,Layer\n"
       "C12,1uF,C_0805,1,1,0,Top\n"
       "C13,1uF,C_0805,2,2,0,Top\n"
       "L1,10uH,L_Bourns,3,3,0,Top\n"
       "U1,TPA3118,DAP0032A,4,4,0,Top\n")


def runner(dnp_board=(), dnp_sch=()):
    r = object.__new__(k.ReleaseRunner)
    r.logs = []
    r.log = r.logs.append
    r._dnp_cache = set(dnp_board) | set(dnp_sch)
    return r


def write(text):
    fd, path = tempfile.mkstemp(suffix=".csv")
    with os.fdopen(fd, "w", newline="") as fh:
        fh.write(text)
    return path


def read(path):
    with open(path, newline="") as fh:
        return fh.read()


class NetlistDnp(unittest.TestCase):
    def test_only_the_real_flag_counts(self):
        path = write(NETLIST)
        try:
            self.assertEqual(k.ReleaseRunner._netlist_dnp(path), {"R1", "C2"})
        finally:
            os.remove(path)

    def test_unreadable_netlist_means_no_dnp(self):
        path = write("<export><components><comp ref=")
        try:
            self.assertEqual(k.ReleaseRunner._netlist_dnp(path), set())
        finally:
            os.remove(path)


class StripDnpCsv(unittest.TestCase):
    def test_no_dnp_leaves_file_byte_identical(self):
        for text in (BOM, POS):
            path = write(text)
            try:
                runner(dnp_board={"X99"})._strip_dnp_csv(path, "BOM")
                self.assertEqual(read(path), text)
            finally:
                os.remove(path)

    def test_removes_dnp_and_keeps_kicad_format(self):
        path = write(BOM)
        try:
            runner(dnp_sch={"C13"})._strip_dnp_csv(path, "BOM")
            lines = read(path).splitlines()
            # untouched rows are exactly as kicad-cli wrote them
            self.assertEqual(lines[0], BOM.splitlines()[0])
            self.assertEqual(lines[2:], BOM.splitlines()[2:])
            # the changed row keeps quoting, fixes the quantity, keeps ranges
            self.assertEqual(lines[1], '"1uF","C12,C14,C17,C19","C_0805","4",'
                                       '"CL21B105KAFNNNE, C0805C105K3RACTU"')
        finally:
            os.remove(path)

    def test_range_is_rebuilt(self):
        path = write(BOM)
        try:
            runner(dnp_board={"C17"})._strip_dnp_csv(path, "BOM")
            self.assertIn('"C12-C14,C19","C_0805","4"', read(path))
        finally:
            os.remove(path)

    def test_row_with_only_dnp_parts_is_dropped(self):
        path = write(BOM)
        try:
            runner(dnp_board={"U1"})._strip_dnp_csv(path, "BOM")
            self.assertNotIn("TPA3118D2DAPR", read(path))
            self.assertEqual(len(read(path).splitlines()), 4)
        finally:
            os.remove(path)

    def test_positions_file(self):
        path = write(POS)
        try:
            runner(dnp_board={"C13"})._strip_dnp_csv(path, "positions file")
            self.assertEqual(read(path), POS.replace("C13,1uF,C_0805,2,2,0,Top\n", ""))
        finally:
            os.remove(path)

    def test_variant_heavy_netlist_keeps_fitted_parts(self):
        # The 1.2.0 failure, end to end: every part carries a variant "dnp"
        # entry and a blank user field called DNP; only C13 is really DNP.
        comps = "".join(
            f'<comp ref="{ref}"><property name="DNP" value=""/>'
            f'<variants><variant name="Alt"><property name="dnp" value="0"/></variant>'
            f'</variants>{"<property name=" + chr(34) + "dnp" + chr(34) + "/>" if ref == "C13" else ""}'
            f'</comp>'
            for ref in ("C12", "C13", "C14", "C17", "C19", "L1", "L2",
                        "R29", "R30", "R31", "U1"))
        net = write(f"<export><components>{comps}</components></export>")
        bom = write(BOM)
        try:
            r = runner()
            del r._dnp_cache
            r.p = type("P", (), {"pcb": None})()
            r._netlist_xml = lambda: net
            self.assertEqual(r._dnp_refs(), {"C13"})
            r._strip_dnp_csv(bom, "BOM")
            self.assertEqual(read(bom), BOM.replace('"C12-C14,C17,C19","C_0805","5"',
                                                    '"C12,C14,C17,C19","C_0805","4"'))
        finally:
            os.remove(net)
            os.remove(bom)

class Refs(unittest.TestCase):
    def test_split_and_join_round_trip(self):
        refs = k.ReleaseRunner._split_refs("C12-C14,C17, R1-R2,J5")
        self.assertEqual(refs, ["C12", "C13", "C14", "C17", "R1", "R2", "J5"])
        self.assertEqual(k.ReleaseRunner._join_refs(refs, True), "C12-C14,C17,R1,R2,J5")
        self.assertEqual(k.ReleaseRunner._join_refs(refs, False), ",".join(refs))


class BoardPdfForFab(unittest.TestCase):
    def test_copy_failure_does_not_raise(self):
        r = runner()
        res = k.StepResult("pcb_pdf", "Board PDF")
        res.ok, res.files = True, [__file__ + ".pdf"]      # isfile() false
        r.results = [res]
        r._export_board_pdf = lambda dest: (_ for _ in ()).throw(PermissionError("locked"))
        self.assertFalse(r._board_pdf_for_fab(os.path.join(tempfile.gettempdir(), "x.pdf")))
        self.assertTrue(any("not added" in m for m in r.logs))

    def test_same_folder_keeps_the_pdf(self):
        fd, pdf = tempfile.mkstemp(suffix=".pdf")
        os.write(fd, b"%PDF")
        os.close(fd)
        try:
            r = runner()
            res = k.StepResult("pcb_pdf", "Board PDF")
            res.ok, res.files = True, [pdf]
            r.results = [res]
            self.assertTrue(r._board_pdf_for_fab(pdf))
            self.assertTrue(os.path.isfile(pdf))
        finally:
            os.remove(pdf)


class IbomArgs(unittest.TestCase):
    HELP = "--dnp-field DNP_FIELD --extra-data-file F --show-fields S"

    def args(self, extra):
        r = runner()
        r.cfg = {"ibom_extra_args": extra}
        r.part_fields = lambda: []

        class P:
            pcb = "board.kicad_pcb"
        r.p = P()
        return r._ibom_args("d", "n", self.HELP, None)

    def test_default_dnp_field(self):
        a = self.args([])
        self.assertEqual(a[a.index("--dnp-field") + 1], "kicad_dnp")

    def test_user_dnp_field_wins_in_both_spellings(self):
        for extra in (["--dnp-field", "DNP"], ["--dnp-field=DNP"], ["--use-ini"]):
            self.assertEqual(sum(x.startswith("--dnp-field") for x in self.args(extra)),
                             1 if extra[0] != "--use-ini" else 0, extra)


if __name__ == "__main__":
    unittest.main()
