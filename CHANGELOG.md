# Changelog

## Unreleased

- InteractiveHtmlBom now leaves out DNP parts. Its command line ignores the
  settings saved from the iBOM dialog and has no DNP field by default, so DNP
  parts were listed. The tool now passes `--dnp-field kicad_dnp`
  (`"ibom_dnp_field"` in the config; `""` turns it off).
- If a part is DNP on the board but not in the schematic, iBOM reads fields from
  the board instead of the schematic netlist, so that DNP is not lost.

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
