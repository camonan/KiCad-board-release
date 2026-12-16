#!/usr/bin/env python3
"""
Build the end-to-end test project in tests/fixtures/testboard/.

Run with a Python that can `import pcbnew` (KiCad 10):
    python3 tests/fixtures/make_testboard.py

The generated files are committed, so tests don't need this script. Re-run it
only to change the test design, then update EXPECTED in test_end_to_end.py.

Every part is there to test one thing that has gone wrong, or could:

  R1 R2 R3  10k, same MPN     fitted; KiCad writes them as the range R1-R3
  R4        10k               DNP in the schematic AND on the board
  R5        4k7               has an ordinary field named "DNP" (blank):
                              NOT a DNP part (1.2.0 dropped parts like this)
  R6        1k                DNP on the board only
  R7        100R              excluded from the BOM; still placed
  C1 C2     1uF, same MPN     fitted
  C3        100nF             DNP in the schematic only (board not updated)

The board also has fab-layer outlines on every part and a fab note on
User.Drawings, so the board PDF has something on each of those pages.
"""

import os
import uuid

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "testboard")
NAME = "testboard"
NS = uuid.UUID("6f1c7c52-6a55-4b0e-9a43-6a7b2f0c0001")

# ref, value, footprint, MPN, sch_dnp, board_dnp, in_bom, extra fields
PARTS = [
    ("R1", "10k", "Resistor_SMD:R_0603_1608Metric", "RC0603FR-0710KL", False, False, True, {}),
    ("R2", "10k", "Resistor_SMD:R_0603_1608Metric", "RC0603FR-0710KL", False, False, True, {}),
    ("R3", "10k", "Resistor_SMD:R_0603_1608Metric", "RC0603FR-0710KL", False, False, True, {}),
    ("R4", "10k", "Resistor_SMD:R_0603_1608Metric", "RC0603FR-0710KL", True, True, True, {}),
    ("R5", "4k7", "Resistor_SMD:R_0603_1608Metric", "RC0603FR-074K7L", False, False, True,
     {"DNP": ""}),
    ("R6", "1k", "Resistor_SMD:R_0603_1608Metric", "RC0603FR-071KL", False, True, True, {}),
    ("R7", "100R", "Resistor_SMD:R_0603_1608Metric", "RC0603FR-07100RL", False, False, False, {}),
    ("C1", "1uF", "Capacitor_SMD:C_0805_2012Metric", "CL21B105KAFNNNE", False, False, True, {}),
    ("C2", "1uF", "Capacitor_SMD:C_0805_2012Metric", "CL21B105KAFNNNE", False, False, True, {}),
    ("C3", "100nF", "Capacitor_SMD:C_0805_2012Metric", "CL21B104KBCNNNC", True, False, True, {}),
]

NOTE = "FAB NOTE TESTNOTE-4417: 1.6MM FR4 ENIG"


def uid(*parts) -> str:
    return str(uuid.uuid5(NS, "/".join(parts)))


# --------------------------------------------------------------- schematic #

def yn(b: bool) -> str:
    return "yes" if b else "no"


def prop(name, value, x, y, hide=False):
    h = " (hide yes)" if hide else ""
    return (f'\t\t(property "{name}" "{value}"\n\t\t\t(at {x} {y} 0)\n'
            f'\t\t\t(effects (font (size 1.27 1.27)){h})\n\t\t)\n')


LIB_SYMBOLS = """\t(lib_symbols
\t\t(symbol "Device:R"
\t\t\t(pin_numbers (hide yes))
\t\t\t(pin_names (offset 0))
\t\t\t(exclude_from_sim no) (in_bom yes) (on_board yes)
\t\t\t(property "Reference" "R" (at 2.032 0 90) (effects (font (size 1.27 1.27))))
\t\t\t(property "Value" "R" (at 0 0 90) (effects (font (size 1.27 1.27))))
\t\t\t(property "Footprint" "" (at -1.778 0 90) (effects (font (size 1.27 1.27)) (hide yes)))
\t\t\t(property "Datasheet" "~" (at 0 0 0) (effects (font (size 1.27 1.27)) (hide yes)))
\t\t\t(symbol "R_0_1"
\t\t\t\t(rectangle (start -1.016 -2.54) (end 1.016 2.54)
\t\t\t\t\t(stroke (width 0.254) (type default)) (fill (type none)))
\t\t\t)
\t\t\t(symbol "R_1_1"
\t\t\t\t(pin passive line (at 0 3.81 270) (length 1.27)
\t\t\t\t\t(name "~" (effects (font (size 1.27 1.27))))
\t\t\t\t\t(number "1" (effects (font (size 1.27 1.27)))))
\t\t\t\t(pin passive line (at 0 -3.81 90) (length 1.27)
\t\t\t\t\t(name "~" (effects (font (size 1.27 1.27))))
\t\t\t\t\t(number "2" (effects (font (size 1.27 1.27)))))
\t\t\t)
\t\t)
\t\t(symbol "Device:C"
\t\t\t(pin_numbers (hide yes))
\t\t\t(pin_names (offset 0.254))
\t\t\t(exclude_from_sim no) (in_bom yes) (on_board yes)
\t\t\t(property "Reference" "C" (at 0.635 2.54 0) (effects (font (size 1.27 1.27))))
\t\t\t(property "Value" "C" (at 0.635 -2.54 0) (effects (font (size 1.27 1.27))))
\t\t\t(property "Footprint" "" (at 0.9652 -3.81 0) (effects (font (size 1.27 1.27)) (hide yes)))
\t\t\t(property "Datasheet" "~" (at 0 0 0) (effects (font (size 1.27 1.27)) (hide yes)))
\t\t\t(symbol "C_0_1"
\t\t\t\t(polyline (pts (xy -2.032 -0.762) (xy 2.032 -0.762))
\t\t\t\t\t(stroke (width 0.508) (type default)) (fill (type none)))
\t\t\t\t(polyline (pts (xy -2.032 0.762) (xy 2.032 0.762))
\t\t\t\t\t(stroke (width 0.508) (type default)) (fill (type none)))
\t\t\t)
\t\t\t(symbol "C_1_1"
\t\t\t\t(pin passive line (at 0 3.81 270) (length 2.794)
\t\t\t\t\t(name "~" (effects (font (size 1.27 1.27))))
\t\t\t\t\t(number "1" (effects (font (size 1.27 1.27)))))
\t\t\t\t(pin passive line (at 0 -3.81 90) (length 2.794)
\t\t\t\t\t(name "~" (effects (font (size 1.27 1.27))))
\t\t\t\t\t(number "2" (effects (font (size 1.27 1.27)))))
\t\t\t)
\t\t)
\t)
"""


def schematic() -> str:
    root = uid("root")
    out = [
        "(kicad_sch\n\t(version 20231120)\n\t(generator \"eeschema\")\n"
        "\t(generator_version \"8.0\")\n",
        f'\t(uuid "{root}")\n\t(paper "A4")\n',
        '\t(title_block\n\t\t(title "Test Board")\n\t\t(rev "A")\n\t)\n',
        LIB_SYMBOLS,
    ]
    for i, (ref, val, fp, mpn, sch_dnp, _board_dnp, in_bom, extra) in enumerate(PARTS):
        lib = "Device:C" if ref.startswith("C") else "Device:R"
        x, y = 30 + 15 * i, 60
        out.append(
            f'\t(symbol\n\t\t(lib_id "{lib}")\n\t\t(at {x} {y} 0)\n\t\t(unit 1)\n'
            f'\t\t(exclude_from_sim no)\n\t\t(in_bom {yn(in_bom)})\n'
            f'\t\t(on_board yes)\n\t\t(dnp {yn(sch_dnp)})\n'
            f'\t\t(uuid "{uid("sym", ref)}")\n')
        out.append(prop("Reference", ref, x + 2, y - 1))
        out.append(prop("Value", val, x + 2, y + 1))
        out.append(prop("Footprint", fp, x, y, hide=True))
        out.append(prop("Datasheet", "~", x, y, hide=True))
        out.append(prop("MPN", mpn, x, y, hide=True))
        for k, v in extra.items():
            out.append(prop(k, v, x, y, hide=True))
        out.append(f'\t\t(pin "1" (uuid "{uid("pin", ref, "1")}"))\n'
                   f'\t\t(pin "2" (uuid "{uid("pin", ref, "2")}"))\n')
        out.append(f'\t\t(instances\n\t\t\t(project "{NAME}"\n'
                   f'\t\t\t\t(path "/{root}"\n\t\t\t\t\t(reference "{ref}")\n'
                   f'\t\t\t\t\t(unit 1)\n\t\t\t\t)\n\t\t\t)\n\t\t)\n\t)\n')
    out.append('\t(sheet_instances\n\t\t(path "/"\n\t\t\t(page "1")\n\t\t)\n\t)\n)\n')
    return "".join(out)


# ------------------------------------------------------------------- board #

def mm(v) -> int:
    return pcbnew.FromMM(v)


def board(path: str) -> None:
    b = pcbnew.BOARD()
    tb = b.GetTitleBlock()
    tb.SetTitle("Test Board")
    tb.SetRevision("A")

    def line(layer, x1, y1, x2, y2, parent=None, width=0.1):
        s = pcbnew.PCB_SHAPE(parent or b)
        s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(pcbnew.VECTOR2I(mm(x1), mm(y1)))
        s.SetEnd(pcbnew.VECTOR2I(mm(x2), mm(y2)))
        s.SetLayer(layer)
        s.SetWidth(mm(width))
        (parent or b).Add(s)
        return s

    # outline 60 x 30 mm
    for x1, y1, x2, y2 in ((100, 100, 160, 100), (160, 100, 160, 130),
                           (160, 130, 100, 130), (100, 130, 100, 100)):
        line(pcbnew.Edge_Cuts, x1, y1, x2, y2, width=0.05)

    root = uid("root")
    for i, (ref, val, fpid, _mpn, _sch_dnp, board_dnp, in_bom, _extra) in enumerate(PARTS):
        fp = pcbnew.FOOTPRINT(b)
        fp.SetFPIDAsString(fpid)
        fp.SetReference(ref)
        fp.SetValue(val)
        fp.SetPath(pcbnew.KIID_PATH(f"/{root}/{uid('sym', ref)}"))
        attrs = pcbnew.FP_SMD
        if board_dnp:
            attrs |= pcbnew.FP_DNP
        if not in_bom:
            attrs |= pcbnew.FP_EXCLUDE_FROM_BOM
        fp.SetAttributes(attrs)
        for n, dx in (("1", -0.8), ("2", 0.8)):
            pad = pcbnew.PAD(fp)
            pad.SetNumber(n)
            pad.SetAttribute(pcbnew.PAD_ATTRIB_SMD)
            pad.SetShape(pcbnew.PAD_SHAPE_RECT)
            pad.SetSize(pcbnew.VECTOR2I(mm(0.8), mm(0.9)))
            pad.SetLayerSet(pad.SMDMask())
            pad.SetPosition(pcbnew.VECTOR2I(mm(dx), 0))
            fp.Add(pad)
        # fab outline, so F.Fab has something on every part
        for x1, y1, x2, y2 in ((-1.4, -0.7, 1.4, -0.7), (1.4, -0.7, 1.4, 0.7),
                               (1.4, 0.7, -1.4, 0.7), (-1.4, 0.7, -1.4, -0.7)):
            line(pcbnew.F_Fab, x1, y1, x2, y2, parent=fp)
        fp.Reference().SetLayer(pcbnew.F_SilkS)
        fp.Reference().SetPosition(pcbnew.VECTOR2I(0, mm(-1.5)))
        fp.Value().SetLayer(pcbnew.F_Fab)
        fp.SetPosition(pcbnew.VECTOR2I(mm(108 + 5 * i), mm(110 + (i % 2) * 8)))
        b.Add(fp)

    # a track, so copper is not empty apart from pads
    t = pcbnew.PCB_TRACK(b)
    t.SetStart(pcbnew.VECTOR2I(mm(105), mm(125)))
    t.SetEnd(pcbnew.VECTOR2I(mm(150), mm(125)))
    t.SetWidth(mm(0.25))
    t.SetLayer(pcbnew.F_Cu)
    b.Add(t)

    # the fab note, on User.Drawings
    txt = pcbnew.PCB_TEXT(b)
    txt.SetText(NOTE)
    txt.SetLayer(pcbnew.Dwgs_User)
    txt.SetPosition(pcbnew.VECTOR2I(mm(130), mm(140)))
    txt.SetTextSize(pcbnew.VECTOR2I(mm(1.5), mm(1.5)))
    b.Add(txt)

    pcbnew.SaveBoard(path, b)


def main() -> None:
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, NAME + ".kicad_pro"), "w") as fh:
        fh.write('{\n  "meta": {\n    "filename": "%s.kicad_pro",\n    "version": 1\n  }\n}\n'
                 % NAME)
    with open(os.path.join(OUT, NAME + ".kicad_sch"), "w") as fh:
        fh.write(schematic())
    board(os.path.join(OUT, NAME + ".kicad_pcb"))
    print("wrote", OUT)


if __name__ == "__main__":
    main()
