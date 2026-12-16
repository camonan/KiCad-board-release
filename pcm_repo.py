#!/usr/bin/env python3
"""
Build a KiCad Plugin and Content Manager (PCM) repository for Board Release.

KiCad users add ONE address in Plugin and Content Manager -> Manage
Repositories, and from then on see every new version and get update
notifications:

    https://github.com/<owner>/<repo>/releases/latest/download/repository.json

The release workflow runs this after building the package and attaches the
three files it writes to the release, so "latest" always serves the newest:

    repository.json   names the repository, points at the two files below
    packages.json     every released version, with download URL, SHA-256, sizes
    resources.zip     the package icon, as <identifier>/icon.png

Usage:
    python3 pcm_repo.py --repo owner/name --out dist/repo  PACKAGE.zip [PACKAGE.zip ...]

Each PACKAGE.zip is a built BoardRelease-<version>-pcm.zip. Its download URL
is the release asset  https://github.com/<repo>/releases/download/v<version>/<file>.
"""

import argparse
import datetime as dt
import hashlib
import io
import json
import os
import sys
import zipfile

SCHEMA = "https://go.kicad.org/pcm/schemas/v1"
# Fields that only belong in a repository's packages.json, never in the
# metadata.json inside a package archive.
DOWNLOAD_FIELDS = ("download_url", "download_sha256", "download_size", "install_size")


def sha256_of(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read_package(path: str) -> tuple[dict, dict, bytes | None]:
    """(metadata, version entry with download fields, icon bytes) for one package zip."""
    with open(path, "rb") as fh:
        blob = fh.read()
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        meta = json.loads(z.read("metadata.json"))
        install_size = sum(i.file_size for i in z.infolist() if not i.is_dir())
        icon = z.read("resources/icon.png") if "resources/icon.png" in z.namelist() else None
    if len(meta.get("versions") or []) != 1:
        sys.exit(f"{path}: metadata.json must list exactly one version")
    version = dict(meta["versions"][0])
    for f in DOWNLOAD_FIELDS:
        version.pop(f, None)
    version.update(download_sha256=sha256_of(blob), download_size=len(blob),
                   install_size=install_size)
    return meta, version, icon


def _vkey(v: str) -> tuple:
    return tuple(int(p) if p.isdigit() else 0 for p in v.split("."))


def build(packages: list[str], repo: str, out: str, now: dt.datetime | None = None) -> dict:
    """Write repository.json, packages.json and resources.zip into `out`."""
    if not packages:
        sys.exit("no package zips given")
    now = now or dt.datetime.now(dt.timezone.utc)
    stamp = int(now.timestamp())
    stamp_utc = now.strftime("%Y-%m-%d %H:%M:%S")
    base = f"https://github.com/{repo}/releases"

    entries = []
    for path in packages:
        meta, version, icon = read_package(path)
        version["download_url"] = (f"{base}/download/v{version['version']}/"
                                   f"{os.path.basename(path)}")
        entries.append((meta, version, icon))

    # newest first; package-level details (name, description...) from the newest
    entries.sort(key=lambda e: _vkey(e[1]["version"]), reverse=True)
    seen, versions = set(), []
    for _, v, _ in entries:
        if v["version"] in seen:
            sys.exit(f"version {v['version']} given twice")
        seen.add(v["version"])
        versions.append(v)
    newest_meta, _, newest_icon = entries[0]
    ids = {e[0]["identifier"] for e in entries}
    if len(ids) != 1:
        sys.exit(f"packages have different identifiers: {sorted(ids)}")

    package = {k: v for k, v in newest_meta.items() if k not in ("$schema", "versions")}
    package["versions"] = versions
    packages_json = json.dumps({"packages": [package]}, indent=2).encode() + b"\n"

    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "packages.json"), "wb") as fh:
        fh.write(packages_json)

    resources = io.BytesIO()
    with zipfile.ZipFile(resources, "w", zipfile.ZIP_DEFLATED) as z:
        if newest_icon:
            info = zipfile.ZipInfo(f"{package['identifier']}/icon.png",
                                   date_time=(2020, 1, 1, 0, 0, 0))
            z.writestr(info, newest_icon)
    resources_blob = resources.getvalue()
    with open(os.path.join(out, "resources.zip"), "wb") as fh:
        fh.write(resources_blob)

    def resource(name: str, blob: bytes) -> dict:
        return {"url": f"{base}/latest/download/{name}", "sha256": sha256_of(blob),
                "update_timestamp": stamp, "update_time_utc": stamp_utc}

    repository = {
        "$schema": SCHEMA + "#/definitions/Repository",
        "name": f"{package['name']} (github.com/{repo})",
        "maintainer": package.get("maintainer") or package["author"],
        "packages": resource("packages.json", packages_json),
        "resources": resource("resources.zip", resources_blob),
    }
    with open(os.path.join(out, "repository.json"), "w") as fh:
        json.dump(repository, fh, indent=2)
        fh.write("\n")
    return {"repository": repository, "packages": json.loads(packages_json)}


KICAD_SCHEMA_PATHS = (
    "/usr/share/kicad/schemas/pcm.v1.schema.json",
    "/usr/local/share/kicad/schemas/pcm.v1.schema.json",
    r"C:\Program Files\KiCad\10.0\share\kicad\schemas\pcm.v1.schema.json",
    "/Applications/KiCad/KiCad.app/Contents/SharedSupport/schemas/pcm.v1.schema.json",
)


def validate(out: str, schema_path: str | None = None) -> None:
    """
    Check the files against the schema KiCad itself ships, so the repository
    is one KiCad will accept. Raises if the schema or jsonschema is missing.
    """
    import jsonschema
    schema_path = schema_path or next((p for p in KICAD_SCHEMA_PATHS if os.path.isfile(p)),
                                      None)
    if not schema_path:
        raise FileNotFoundError("KiCad's pcm.v1.schema.json not found - is KiCad installed?")
    with open(schema_path, encoding="utf-8") as fh:
        schema = json.load(fh)
    for name, definition in (("repository.json", "Repository"),
                             ("packages.json", "PackageArray")):
        with open(os.path.join(out, name), encoding="utf-8") as fh:
            jsonschema.validate(json.load(fh), {**schema, "$ref": f"#/definitions/{definition}"})
    with open(os.path.join(out, "repository.json"), encoding="utf-8") as fh:
        repo = json.load(fh)
    for key, name in (("packages", "packages.json"), ("resources", "resources.zip")):
        with open(os.path.join(out, name), "rb") as fh:
            if sha256_of(fh.read()) != repo[key]["sha256"]:
                raise ValueError(f"{name} does not match its sha256 in repository.json")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--repo", required=True, help="GitHub owner/name")
    ap.add_argument("--out", required=True, help="folder to write the three files into")
    ap.add_argument("--validate", action="store_true",
                    help="check the result against KiCad's own schema (needs KiCad "
                         "and the jsonschema module)")
    ap.add_argument("packages", nargs="+", help="BoardRelease-<version>-pcm.zip files")
    args = ap.parse_args()
    result = build(args.packages, args.repo, args.out)
    if args.validate:
        validate(args.out)
        print("valid against KiCad's PCM schema")
    vs = [v["version"] for v in result["packages"]["packages"][0]["versions"]]
    print(f"PCM repository in {args.out}: versions {', '.join(vs)}")


if __name__ == "__main__":
    main()
