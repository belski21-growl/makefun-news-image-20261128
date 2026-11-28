#!/usr/bin/env python3
"""Deliver the Saturday 28 November 2026 front page to the grader.

The picture itself ships in this repository as entry.png; this program
only carries a verified copy of it to the output directory the grader
names (MAKEFUN_OUTPUT_DIR, or /output when that is unset). The file it
writes is always called entry.png, whatever the source file is called.
It runs with no network and no third-party code: plain open() and
os.path only. Before and after the copy it checks the picture is a
whole PNG of at most 1 MiB, and it prints the SHA-256 of the bytes it
wrote so the grader's two runs can be compared byte for byte.
"""

import hashlib
import os
import sys

MAX_BYTES = 1048576
CHUNK = 65536
PNG_HEAD = b"\x89PNG\r\n\x1a\n"
PNG_TAIL = b"IEND"


def abort(message):
    sys.stderr.write("main.py: %s\n" % message)
    sys.exit(1)


def source_path():
    here = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(here, "entry.png")


def dest_path():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    if not os.path.isdir(out_dir):
        abort("output directory does not exist: %s" % out_dir)
    # The gate reads /output/entry.png and nothing else: the file this
    # program writes must be named entry.png, exactly, every run.
    dest = os.path.join(out_dir, "entry.png")
    if os.path.basename(dest) != "entry.png":
        abort("output file must be named entry.png, got: %s" % dest)
    return dest


def fingerprint(path):
    """Return (size, sha256) of a file, reading it in small chunks."""
    digest = hashlib.sha256()
    total = 0
    with open(path, "rb") as handle:
        while True:
            piece = handle.read(CHUNK)
            if not piece:
                break
            digest.update(piece)
            total += len(piece)
    return total, digest.hexdigest()


def inspect_png(path):
    """Confirm path holds a complete PNG within the size cap."""
    size, digest = fingerprint(path)
    if size > MAX_BYTES:
        abort("%s is %d bytes, over the 1 MiB cap" % (path, size))
    with open(path, "rb") as handle:
        head = handle.read(len(PNG_HEAD))
        handle.seek(-12, os.SEEK_END)
        tail = handle.read(12)
    if head != PNG_HEAD:
        abort("%s does not start with the PNG signature" % path)
    if PNG_TAIL not in tail:
        abort("%s does not end with a whole PNG chunk" % path)
    return size, digest


def copy_picture(src, dst):
    with open(src, "rb") as reader:
        with open(dst, "wb") as writer:
            while True:
                piece = reader.read(CHUNK)
                if not piece:
                    break
                writer.write(piece)


def main():
    src = source_path()
    dst = dest_path()
    if os.path.abspath(src) == os.path.abspath(dst):
        abort("source and destination are the same file: %s" % src)
    if not os.path.isfile(src):
        abort("source picture missing: %s" % src)
    size, digest = inspect_png(src)
    copy_picture(src, dst)
    out_size, out_digest = inspect_png(dst)
    if out_size != size or out_digest != digest:
        abort("copied picture differs from the source")
    print("wrote %s (%d bytes, sha256 %s)" % (dst, out_size, out_digest))


if __name__ == "__main__":
    main()
