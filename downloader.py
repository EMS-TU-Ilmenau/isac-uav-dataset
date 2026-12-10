#!/usr/bin/env python3
"""Download REFODAT scenarios via BitTorrent and verify their extracted HDF5 files."""
import argparse
import hashlib
import os
from pathlib import Path
import shutil
import sys
import tarfile
import tempfile
import time
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from tqdm import tqdm


REFODAT_DERIVATE = "refodat_derivate_00000109"
TORRENT_PATH = Path(__file__).resolve().with_name(f"{REFODAT_DERIVATE}.torrent")
TORRENT_URL = f"https://refodat.de/servlets/GetTorrentServlet?derivateId={REFODAT_DERIVATE}"
MAX_TORRENT_BYTES = 32 * 1024 * 1024
STALL_TIMEOUT = 120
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
                screen.addnstr(
                    0,
                    0,
                    "Up/Down: move | Space: toggle | A: all/none | Enter: download | Esc: cancel",
                    width - 1,
                )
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
            elif key in (ord("a"), ord("A")):
                if len(selected) == len(names):
                    selected.clear()
                else:
                    selected.update(range(len(names)))
            elif key in (curses.KEY_ENTER, 10, 13):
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


def files_to_download(archive, checksums, args):
    missing = {
        name: checksum for name, checksum in checksums.items()
        if args.overwrite or not (args.output_dir / name).is_file()
        or not matches_checksum(args.output_dir / name, checksum)
    }
    if not missing:
        print(f"{archive}: existing files verified", flush=True)
    return missing


def load_torrent(libtorrent):
    if TORRENT_PATH.is_file():
        return libtorrent.torrent_info(str(TORRENT_PATH))

    print("Fetching the torrent descriptor from REFODAT", flush=True)
    request = Request(TORRENT_URL, headers={"User-Agent": "ISAC-UAV-Dataset downloader"})
    try:
        with urlopen(request, timeout=30) as response:
            if response.headers.get_content_type() == "text/html":
                raise ValueError("REFODAT returned a web page instead of the torrent descriptor.")
            descriptor = response.read(MAX_TORRENT_BYTES + 1)
    except HTTPError as error:
        if error.code == 404:
            raise ValueError("The torrent descriptor is not yet available on REFODAT.") from error
        raise

    if len(descriptor) > MAX_TORRENT_BYTES:
        raise ValueError("The REFODAT torrent descriptor exceeds the download size limit.")
    try:
        return libtorrent.torrent_info(libtorrent.bdecode(descriptor))
    except (RuntimeError, ValueError, TypeError) as error:
        raise ValueError("REFODAT returned an invalid torrent descriptor.") from error


def torrent_archives(libtorrent, info, wanted):
    files = libtorrent.filenames(info.layout(), libtorrent.renamed_files())
    archives = {}
    for index in range(files.num_files()):
        path = Path(files.file_path(index))
        if path.name not in wanted:
            continue
        if path.is_absolute() or ".." in path.parts:
            raise ValueError(f"Invalid archive path in torrent: {path}")
        if path.name in archives:
            raise ValueError(f"Ambiguous archive name in torrent: {path.name}")
        archives[path.name] = (index, path)
    absent = sorted(wanted - archives.keys())
    if absent:
        raise ValueError(f"Selected archives are missing from the torrent: {', '.join(absent)}")
    return archives


def download_torrent(libtorrent, session, info, indices, destination):
    priorities = [0] * info.num_files()
    for index in indices:
        priorities[index] = 4
    params = libtorrent.add_torrent_params()
    params.ti = info
    params.save_path = str(destination.resolve())
    params.file_priorities = priorities
    handle = session.add_torrent(params)
    last_progress = time.monotonic()
    last_done = 0
    try:
        status = handle.status()
        with tqdm(
            total=status.total_wanted,
            unit="B",
            unit_scale=True,
            unit_divisor=1024,
        ) as progress:
            while True:
                status = handle.status()
                if status.errc.value():
                    raise RuntimeError(status.errc.message())
                if status.total_wanted_done > last_done:
                    progress.update(status.total_wanted_done - last_done)
                    last_done = status.total_wanted_done
                    last_progress = time.monotonic()
                if status.is_finished:
                    break
                if time.monotonic() - last_progress >= STALL_TIMEOUT:
                    raise RuntimeError(
                        f"Torrent made no progress for {STALL_TIMEOUT} seconds. "
                        "Check that the REFODAT web seed or torrent peers are reachable."
                    )
                time.sleep(0.5)
    finally:
        session.remove_torrent(handle)


def extract_archive(downloaded, checksums, staging, output_dir, progress):
    with tarfile.open(downloaded, mode="r:bz2") as bundle:
        for name, checksum in checksums.items():
            member = bundle.getmember(name)
            if not member.isfile():
                raise ValueError(f"{name} is not a regular file in {downloaded.name}")
            with bundle.extractfile(member) as source, (staging / name).open("wb") as target:
                shutil.copyfileobj(source, target)
            if not matches_checksum(staging / name, checksum):
                raise ValueError(f"SHA-256 mismatch for {name}")
            progress.update(1)
    for name in checksums:
        (staging / name).replace(output_dir / name)


def download_scenarios(scenarios, selected, args):
    jobs = []
    for scenario in selected:
        needed = {}
        for archive, checksums in scenarios[scenario].items():
            missing = files_to_download(archive, checksums, args)
            if missing:
                needed[f"{archive}.tar.bz2"] = missing
        if needed:
            jobs.append((scenario, needed))
    if not jobs:
        return

    try:
        import libtorrent
    except ImportError as error:
        raise ValueError("Torrent downloading requires libtorrent. Install requirements.txt.") from error

    info = load_torrent(libtorrent)
    wanted = {name for _, needed in jobs for name in needed}
    archives = torrent_archives(libtorrent, info, wanted)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    print(f"\n======== Stage 1/2: {'Download'.center(15)} ========", flush=True)
    with tempfile.TemporaryDirectory(dir=args.output_dir) as temporary_dir:
        staging = Path(temporary_dir)
        payload = staging / "torrent"
        # Close the session before extracting so pending disk writes are flushed.
        session = libtorrent.session()
        try:
            download_torrent(
                libtorrent,
                session,
                info,
                [archives[name][0] for name in wanted],
                payload,
            )
        finally:
            del session

        validation_count = sum(
            len(checksums)
            for _, needed in jobs
            for checksums in needed.values()
        )
        print("\n======== Stage 2/2: File Validation ========", flush=True)
        with tqdm(total=validation_count, unit="file") as progress:
            for _, needed in jobs:
                for name, checksums in needed.items():
                    downloaded = payload / archives[name][1]
                    extract_archive(downloaded, checksums, staging, args.output_dir, progress)
                    if args.no_cleanup:
                        downloaded.replace(args.output_dir / name)


def print_welcome():
    print(
        """
ISAC-UAV-DATASET
----------------
REFODAT downloader

Welcome! I'll download your selected files via BitTorrent and verify their SHA-256 checksums.

If the download stalls, your network may block BitTorrent traffic. You can find the dataset for manual download at:
https://refodat.de/

----------------
If you encounter technical issues, please contact:

Steffen Schieler | steffen.schieler@tu-ilmenau.de
Electronic Measurements and Signal Processing Group (EMS)
Technische Universität Ilmenau

""",
        flush=True,
    )


def wait_for_keypress():
    if not sys.stdin.isatty():
        return

    print("Press any key to continue...", end="", flush=True)
    if os.name == "nt":
        import msvcrt

        msvcrt.getch()
    else:
        import termios
        import tty

        fd = sys.stdin.fileno()
        previous = termios.tcgetattr(fd)
        try:
            tty.setraw(fd)
            sys.stdin.read(1)
        finally:
            termios.tcsetattr(fd, termios.TCSADRAIN, previous)
    print(flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("-s", "--scenario", nargs="+", help="Scenario names to download")
    selection.add_argument("--all", action="store_true", help="Download every scenario")
    parser.add_argument("--output-dir", type=Path, default=Path.cwd())
    parser.add_argument("--shasum-file", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("-nc", "--no-cleanup", action="store_true", help="Keep downloaded archives")
    parser.add_argument("-o", "--overwrite", action="store_true", help="Download and replace existing files")
    args = parser.parse_args()
    print_welcome()
    wait_for_keypress()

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

        download_scenarios(scenarios, selected, args)
    except (OSError, EOFError, ValueError, KeyError, RuntimeError, tarfile.TarError) as error:
        print(f"Download failed: {error}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\nDownload cancelled.", file=sys.stderr)
        return 130
    return 0


if __name__ == "__main__":
    sys.exit(main())
