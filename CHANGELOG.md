# Changelog

## 1.2.1

- **Fixed: the manufacturing BOM and positions files lost almost every part**
  (1.2.0 only). The new DNP check read the schematic netlist too loosely: any
  entry called "dnp" inside a part counted, including KiCad 10 variant
  settings (where `value="0"` means the part *is* fitted) and ordinary fields
  named "DNP". Nearly every part was taken out. Now only KiCad's own
  Do-not-populate flag counts.
- The DNP check now refuses to remove more than half the parts in a file. If
  it would, the file is left exactly as KiCad wrote it, the step shows a
  warning, and the log lists which parts were marked DNP on the board and in
  the schematic.
- Rows without a DNP part are left exactly as KiCad wrote them. 1.2.0 rewrote
  the whole CSV, dropping KiCad's quoting and switching to Windows line endings.
- Fixed: a locked or missing board PDF could stop the manufacturing step
  before the Manufacturing zip was rebuilt, leaving last run's zip in place.
  The drawing is now optional to the step; the gerbers, BOM and zip are
  always made.
- Fixed: a board PDF left in `02_Manufacturing/` by an earlier run is removed
  before zipping, so turning `"manufacturing_board_pdf"` off really leaves it
  out.
- iBOM keeps reading part fields from the schematic netlist, as in 1.1.0.
  1.2.0 switched it to the board when a part was DNP only on the board, which
  could lose the part-number columns. That case is now a note in the log.
- `--dnp-field=NAME` (with `=`) in `ibom_extra_args` is respected.
- Notes layers are only added when the board PDF is one page per layer, so a
  KiCad 8 single-page PDF looks as it did in 1.1.0.
- Added regression tests (`tests/`). `build.py` runs them and will not build a
  package if any fail, so the release workflow cannot publish a broken build.

## 1.2.0

- InteractiveHtmlBom now leaves out DNP parts. Its command line ignores the
  settings saved from the iBOM dialog and has no DNP field by default, so DNP
  parts were listed. The tool now passes `--dnp-field kicad_dnp`
  (`"ibom_dnp_field"` in the config; `""` turns it off).
- If a part is DNP on the board but not in the schematic, iBOM reads fields from
  the board instead of the schematic netlist, so that DNP is not lost.
- DNP parts are now always left out of the manufacturing BOM and positions
  files, whether DNP was set in the schematic or on the board. Before, a DNP
  set only on the board stayed in the BOM, and the fallback BOM exports kept
  every DNP part.
- The board PDF is now included in `02_Manufacturing/` and the
  Manufacturing zip as a board drawing for the fab (`"manufacturing_board_pdf"`).
- The board PDF now has a page for each drawing, comment or `User.N` layer
  with something drawn on it at board level, so fab and assembly notes appear.
  The board outline (`Edge.Cuts`) is printed on every page
  (`"pcb_pdf_common_layers"`).

## 1.1.0

- The archive folder now defaults to the open project's own `archive/` folder
  (`<project>/archive/<revision>/`) instead of a path carried over from the last
  project. An existing `<project>/Archive` folder is still used.
- `archive_root` is saved relative to the project (blank for the default), so
  configs survive copying or moving a project. `{project}` and `{project_dir}`
  can be used in the path.
- A fixed absolute `archive_root` in the user-wide config is ignored unless it,
  or `folder_template`, includes `{project}`.

## 1.0.0

Initial release.
