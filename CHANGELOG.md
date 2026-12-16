# Changelog

## 1.2.1

- **Fixed: the manufacturing BOM and positions files lost almost every part**
  (1.2.0 only). The new DNP check read the schematic netlist too loosely: any
  entry called "dnp" inside a part counted, including KiCad 10 variant
  settings (where `value="0"` means the part *is* fitted) and ordinary fields
  named "DNP". Nearly every part was taken out. Now only KiCad's own
  Do-not-populate flag counts.
- Rows without a DNP part are left exactly as KiCad wrote them. 1.2.0 rewrote
  the whole CSV, dropping KiCad's quoting and changing line endings.
- The assembly BOM now leaves out parts marked DNP in the schematic only.
  Before (1.1.0 too) it only looked at the board.
- If InteractiveHtmlBom's options cannot be read, the log now says loudly that
  DNP and part-number columns were not applied, instead of quietly leaving
  them out.
- Fixed: a locked or missing board PDF could stop the manufacturing step
  before the Manufacturing zip was rebuilt, leaving last run's zip in place.
  The gerbers, BOM and zip are now always made.
- Fixed: a board PDF left in `02_Manufacturing/` by an earlier run is removed
  before zipping, so turning `"manufacturing_board_pdf"` off really leaves it
  out.
- iBOM keeps reading part fields from the schematic netlist, as in 1.1.0.
  1.2.0 switched it to the board when a part was DNP only on the board, which
  could lose the part-number columns. That case is now a note in the log.
- `--dnp-field=NAME` (with `=`) in `ibom_extra_args` is respected.
- Notes layers are only added when the board PDF is one page per layer, so a
  KiCad 8 single-page PDF looks as it did in 1.1.0.
- **Tests.** `tests/test_end_to_end.py` runs the whole plugin with real
  KiCad on a test board (`tests/fixtures/testboard`) and checks every output:
  BOM and positions files byte for byte, both zips, both PDFs, both HTML
  BOMs, reports, STEP, source zip and manifest. `build.py` runs all tests and
  will not build a package if one fails. The release workflow installs KiCad
  and requires the end-to-end test, so a tag cannot publish an unchecked
  package. Run against 1.2.0, these tests fail.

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
