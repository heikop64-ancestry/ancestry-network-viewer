"""Build a static mobile site from this checkout, without any GEDCOM files."""

import argparse
import hashlib
import io
import json
import re
import tarfile
from pathlib import Path
from urllib.request import urlopen
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

MOBILE = Path(__file__).resolve().parent
ROOT = MOBILE.parent
RUNTIME_URL = "https://registry.npmjs.org/pyodide/-/pyodide-0.27.7.tgz"
RUNTIME_SHA512 = (
    "45449526585075f59f80ef615470a25e81be9d5650452e43f45ce0a4b27f55c806"
    "04b4802a83cbf244e23a29316c7426d6444849e59405dba51203b6eaaa5244"
)
RUNTIME_FILES = (
    "pyodide.mjs", "pyodide.asm.js", "pyodide.asm.wasm",
    "pyodide-lock.json", "python_stdlib.zip",
)
SITE_FILES = (
    "index.html", "app.mjs", "style.css", "engine.mjs", "worker.mjs", "local-gedcom.mjs", "path-graph.mjs",
    "manifest.webmanifest", "icon.svg", "icon-192.png", "icon-512.png",
)


def build(output, runtime_archive, revision):
    if not re.fullmatch(r"[A-Za-z0-9._-]{1,64}", revision):
        raise ValueError("Invalid source revision")
    if runtime_archive:
        runtime = runtime_archive.read_bytes()
    else:
        with urlopen(RUNTIME_URL, timeout=60) as response:
            runtime = response.read()
    if hashlib.sha512(runtime).hexdigest() != RUNTIME_SHA512:
        raise ValueError("Unexpected Pyodide archive checksum")

    shared = [ROOT / name for name in ("i18n.py", "translations_en.json", "search_filters.py")]
    for package in ("gedcom", "genealogy"):
        shared.extend(sorted((ROOT / package).glob("*.py")))
    bundle = io.BytesIO()
    with ZipFile(bundle, "w", ZIP_DEFLATED) as archive:
        for path in shared:
            archive.writestr(ZipInfo(path.relative_to(ROOT).as_posix()), path.read_bytes(),
                             compress_type=ZIP_DEFLATED)
        archive.writestr(ZipInfo("mobile_core.py"), (MOBILE / "core.py").read_bytes(),
                         compress_type=ZIP_DEFLATED)

    assets = {name: (MOBILE / name).read_bytes() for name in SITE_FILES}
    assets["core.zip"] = bundle.getvalue()
    assets["version.json"] = json.dumps({"revision": revision}).encode()
    assets["LICENSE"] = (ROOT / "LICENSE").read_bytes()
    assets["legal_metadata.json"] = (ROOT / "legal_metadata.json").read_bytes()
    assets["PYODIDE_NOTICE.txt"] = (
        "Pyodide 0.27.7 (MPL-2.0) includes CPython and its standard library (PSF license).\n"
        "Source and full notices: https://github.com/pyodide/pyodide/tree/0.27.7\n"
        "CPython license: https://docs.python.org/3/license.html\n"
    ).encode()
    with tarfile.open(fileobj=io.BytesIO(runtime), mode="r:gz") as archive:
        for name in RUNTIME_FILES:
            assets[f"runtime/{name}"] = archive.extractfile(f"package/{name}").read()

    digest = hashlib.sha256()
    for name, contents in sorted(assets.items()):
        digest.update(name.encode())
        digest.update(hashlib.sha256(contents).digest())
    worker = (MOBILE / "service-worker.js").read_text(encoding="utf-8")
    digest.update(worker.encode())
    assets["sw.js"] = worker.replace("__BUILD_ID__", digest.hexdigest()[:16]).replace(
        "__ASSETS__", json.dumps(["./", *sorted(assets)])
    ).encode()
    for name, contents in assets.items():
        target = output / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(contents)
    print(f"Mobile build {revision}: {output}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--runtime-archive", type=Path)
    parser.add_argument("--revision", default="local")
    args = parser.parse_args()
    build(args.out, args.runtime_archive, args.revision)
