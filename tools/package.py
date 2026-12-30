"""Build offline packages without reading the user's runtime or profile folders."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile
import zipfile

from prepare import BASE, BUILD, populate, source, __version__

DIST = BASE / "dist"


def sha(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def windows_runtime(stage, cache):
    # The dependency loader verifies each archive against windows/dependencies.json.
    index = json.loads((stage / "windows/dependencies.json").read_bytes())
    scratch = stage / "build/windows-downloads"
    scratch.mkdir(parents=True)
    for dep in [index["python"], *index["wheels"], *index["cores"]]:
        name = dep.get("filename") or dep["url"].rsplit("/", 1)[1]
        cached = cache / name
        if cached.is_file() and not cached.is_symlink() and sha(cached) == dep["sha256"]:
            shutil.copyfile(cached, scratch / name)
    subprocess.run([sys.executable, "-B", str(stage / "scripts/fetch_windows.py")], check=True)
    cache.mkdir(parents=True, exist_ok=True)
    for dep in scratch.iterdir():
        if not (cache / dep.name).exists() and not (cache / dep.name).is_symlink():
            shutil.copyfile(dep, cache / dep.name)
    shutil.rmtree(stage / "build")
    if not (stage / "windows/runtime/python.exe").is_file():
        raise ValueError("Нет встроенного Python")


def metadata(entry):
    entry.mtime = 0
    entry.uid = entry.gid = 0
    entry.uname = entry.gname = ""
    entry.mode = 0o755 if entry.isdir() or entry.mode & 0o111 else 0o644
    entry.pax_headers = {}
    return entry


def package(repo, windows, cache):
    label = "windows" if windows else "linux"
    name = "alisa-voice-" + label
    with tempfile.TemporaryDirectory(dir=BUILD) as folder:
        root = Path(folder) / name
        root.mkdir()
        populate(repo, root)
        if windows:
            windows_runtime(root, cache)
            shutil.rmtree(root / "assets/vpn/linux-amd64")
            target, manifest, package_id = "windows-amd64", "windows-package.json", "alisa-voice-windows-native"
        else:
            shutil.rmtree(root / "windows")
            (root / "START-WINDOWS.cmd").unlink()
            shutil.copyfile(BASE / "tools/release.py", root / "scripts/release.py")
            target, manifest, package_id = "linux-x86_64", "package-manifest.json", "alisa-voice"
        (root / "scripts/fetch_windows.py").unlink()
        files = {}
        for file in sorted(root.rglob("*")):
            if file.is_symlink():
                raise RuntimeError("В пакет попала ссылка")
            if file.is_file():
                files[file.relative_to(root).as_posix()] = sha(file)
        data = dict(schema=1, package=package_id, platform=target, version=__version__, files=files)
        (root / manifest).write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
        # Validate with the same code used by the installer, not a second schema.
        subprocess.run([sys.executable, "-B", "-c",
                        "import sys; from alisa_cli.app_install import validate; "
                        "validate('.', sys.argv[1], sys.argv[2], strict=True)", target, __version__],
                       cwd=root, check=True)
        archive = Path(folder) / (name + (".zip" if windows else ".tar.gz"))
        if windows:
            with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as out:
                for file in [*files, manifest]:
                    info = zipfile.ZipInfo(name + "/" + file)
                    info.create_system = 3
                    info.external_attr = 0o100644 << 16
                    info.compress_type = zipfile.ZIP_DEFLATED
                    with (root / file).open("rb") as src, out.open(info, "w") as dst:
                        shutil.copyfileobj(src, dst)
        else:
            with gzip.GzipFile(archive, "wb", mtime=0) as stream:
                with tarfile.open(fileobj=stream, mode="w") as out:
                    out.add(root, arcname=name, filter=metadata)
        output = DIST / archive.name
        checksum = sha(archive)
        archive.replace(output)
        output.with_suffix(output.suffix + ".sha256").write_text(
            checksum + "  " + output.name + "\n", encoding="ascii")
        print(target, len(files), output, checksum)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path)
    parser.add_argument("--windows-cache", type=Path, default=BUILD / "windows-downloads")
    parser.add_argument("--platform", choices=("linux", "windows", "all"), default="linux")
    parser.add_argument("--tag", default="v" + __version__)
    args = parser.parse_args()
    if args.tag != "v" + __version__:
        parser.error("Тег не соответствует версии программы")
    BUILD.mkdir(exist_ok=True)
    DIST.mkdir(exist_ok=True)
    repo = source(args.source)
    for system in ("linux", "windows"):
        if args.platform in (system, "all"):
            package(repo, system == "windows", args.windows_cache)
