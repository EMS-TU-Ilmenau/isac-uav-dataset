#!/usr/bin/env python3
"""Download REFODAT scenarios and verify their extracted HDF5 files."""
import argparse
import hashlib
from pathlib import Path
import shutil
import sys
import tarfile
import tempfile
from urllib.parse import quote, urlsplit
from urllib.request import urlopen


BASE_URL = "https://refodat.de/servlets/MCRFileNodeServlet/refodat_derivate_00000109/"
DEFAULT_MANIFEST = Path(__file__).with_name("scenarios.checksum")


def load_manifest(path):
    scenarios = {}
    for line in path.read_text().splitlines():
        if not line.strip():
            continue
        checksum, filename = line.split(maxsplit=1)
        archive, kind = filename.rsplit("_", 1)
        if (kind not in {"channel.h5", "target.h5"}
                or Path(filename).name != filename
                or len(checksum) != 64
                or any(c not in "0123456789abcdefABCDEF" for c in checksum)):
            raise ValueError(f"Invalid checksum entry for {filename}")
        scenario, _receiver = archive.rsplit("_", 1)
        scenarios.setdefault(scenario, {}).setdefault(archive, {})[filename] = checksum.lower()
    if not scenarios:
        raise ValueError(f"No scenarios in {path}")
    return scenarios


def choose_scenarios(names):
    try:
        import curses
    except ImportError as error:
        raise ValueError(
            "Interactive selection requires curses. On Windows, install windows-curses "
            "or use --scenario or --all."
        ) from error

    def menu(screen):
        cursor = 0
        selected = set()
        while True:
            height, width = screen.getmaxyx()
            screen.erase()
            if height >= 4 and width >= 2:
                screen.addnstr(0, 0, "Up/Down: move | Space: toggle | Enter: download | Esc: cancel", width - 1)
                visible = height - 2
                start = min(max(0, cursor - visible + 1), max(0, len(names) - visible))
                for row, name in enumerate(names[start:start + visible], start=1):
                    index = start + row - 1
                    mark = "x" if index in selected else " "
                    style = curses.A_REVERSE if index == cursor else curses.A_NORMAL
                    screen.addnstr(row, 0, f"[{mark}] {name}", width - 1, style)
                screen.addnstr(height - 1, 0, f"{len(selected)} selected", width - 1)
            screen.refresh()

            key = screen.getch()
            if key == curses.KEY_UP:
                cursor = max(0, cursor - 1)
            elif key == curses.KEY_DOWN:
                cursor = min(len(names) - 1, cursor + 1)
            elif key == ord(" "):
                selected.symmetric_difference_update({cursor})
            elif key in (curses.KEY_ENTER, 10, 13) and selected:
                return [name for index, name in enumerate(names) if index in selected]
            elif key == 27:
                return []

    try:
        return curses.wrapper(menu)
    except curses.error as error:
        raise ValueError("Cannot open the terminal menu. Use --scenario or --all.") from error


def matches_checksum(path, expected):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(8 * 1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest() == expected


def download_archive(archive, checksums, args):
    missing = {
        name: checksum for name, checksum in checksums.items()
        if args.overwrite or not (args.output_dir / name).is_file()
        or not matches_checksum(args.output_dir / name, checksum)
    }
    if not missing:
        print(f"{archive}: existing files verified", flush=True)
        return

    archive_name = f"{archive}.tar.bz2"
    url = f"{args.base_url.rstrip('/')}/{quote(archive_name, safe='')}"
    with tempfile.TemporaryDirectory(dir=args.output_dir) as temporary_dir:
        staging = Path(temporary_dir)
        local_archive = args.archive_dir / archive_name if args.archive_dir else None
        if local_archive is not None:
            downloaded = local_archive
            print(f"{archive}: checking local archive", flush=True)
        else:
            downloaded = staging / archive_name
            print(f"{archive}: downloading from REFODAT", flush=True)
            with urlopen(url, timeout=60) as response:
                if urlsplit(response.geturl()).path.rstrip("/") == "/pow-challenge":
                    raise ValueError(
                        f"REFODAT requires a browser security check for {archive_name}. "
                        f"Open {url} in a browser and pass the download folder with --archive-dir."
                    )
                header = response.read(3)
                if header != b"BZh":
                    raise ValueError(f"REFODAT did not return a bzip2 archive for {archive_name}: {url}")
                with downloaded.open("wb") as stream:
                    stream.write(header)
                    shutil.copyfileobj(response, stream)
        with tarfile.open(downloaded, mode="r:bz2") as bundle:
            for name, checksum in missing.items():
                member = bundle.getmember(name)
                if not member.isfile():
                    raise ValueError(f"{name} is not a regular file in {archive_name}")
                with bundle.extractfile(member) as source, (staging / name).open("wb") as target:
                    shutil.copyfileobj(source, target)
                if not matches_checksum(staging / name, checksum):
                    raise ValueError(f"SHA-256 mismatch for {name}")
        for name in missing:
            (staging / name).replace(args.output_dir / name)
        if args.no_cleanup and local_archive is None:
            downloaded.replace(args.output_dir / archive_name)
    print(f"{archive}: files verified", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("-s", "--scenario", nargs="+", help="Scenario names to download")
    selection.add_argument("--all", action="store_true", help="Download every scenario")
    parser.add_argument("--output-dir", type=Path, default=Path.cwd())
    parser.add_argument("--shasum-file", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--base-url", default=BASE_URL, help="REFODAT download directory URL")
    parser.add_argument("--archive-dir", type=Path, help="Use archives already downloaded to this directory")
    parser.add_argument("-nc", "--no-cleanup", action="store_true", help="Keep downloaded archives")
    parser.add_argument("-o", "--overwrite", action="store_true", help="Download and replace existing files")
    args = parser.parse_args()

    try:
        scenarios = load_manifest(args.shasum_file)
        if args.scenario:
            unknown = [name for name in args.scenario if name not in scenarios]
            if unknown:
                parser.error(f"unknown scenario: {', '.join(unknown)}")
            selected = list(dict.fromkeys(args.scenario))
        elif args.all or not sys.stdin.isatty():
            selected = list(scenarios)
        else:
            selected = choose_scenarios(list(scenarios))

        if selected:
            args.output_dir.mkdir(parents=True, exist_ok=True)
        for scenario in selected:
            for archive, checksums in scenarios[scenario].items():
                download_archive(archive, checksums, args)
    except (OSError, EOFError, ValueError, KeyError, tarfile.TarError) as error:
        print(f"Download failed: {error}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\nDownload cancelled.", file=sys.stderr)
        return 130
    return 0


if __name__ == "__main__":
    sys.exit(main())
