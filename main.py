#!/usr/bin/env python3
"""Ship the finished front page to the grading sandbox.

The newspaper artwork itself is already rendered and stored next to this
file as entry.png. This script does one narrow job: carry that file, byte
for byte, into the directory the grader points at, and prove the copy
arrived intact. It never draws anything and never edits pixels.

How the handoff works, step by step:

1. Find entry.png beside this script (never trust the working directory).
2. Read the destination directory from MAKEFUN_OUTPUT_DIR and make sure
   it exists before touching anything.
3. Refuse outright if source and destination are the same file.
4. Check the source before copying: PNG magic up front, IEND chunk at
   the back, size within the one-mebibyte cap, and a streaming SHA-256.
5. Copy in 64 KiB blocks while hashing what lands on disk.
6. Check the copy the same way and demand the digest match the source.

Any failure stops the run with a plain message on stderr and a non-zero
exit code. Nothing is left half-written and silently accepted.
"""

import hashlib
import os
import sys

BLOCK_BYTES = 64 * 1024
MAX_BYTES = 1024 * 1024
PNG_HEAD = b"\x89PNG\r\n\x1a\n"
PNG_TAIL = b"\x00\x00\x00\x00IEND\xaeB`\x82"
SOURCE_NAME = "entry.png"
DEST_NAME = "entry.png"


def abort(message):
    """Stop the run loudly: one line on stderr, exit code 1."""
    sys.stderr.write("entry ship failed: " + message + "\n")
    sys.exit(1)


def stream_digest(path):
    """SHA-256 of a file, read in blocks so big files stay light."""
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        while True:
            block = handle.read(BLOCK_BYTES)
            if not block:
                break
            digest.update(block)
    return digest.hexdigest()


def inspect_png(path, role):
    """Prove a file is a complete PNG under the size cap.

    Returns (size_in_bytes, sha256_hex) after checking the PNG magic at
    the front, the IEND chunk at the back, and the size limit. `role`
    is only used to make failure messages say which side broke.
    """
    try:
        size = os.path.getsize(path)
    except OSError as exc:
        abort("cannot stat %s file %s (%s)" % (role, path, exc))
    if size > MAX_BYTES:
        abort("%s file %s is %d bytes, over the %d cap"
              % (role, path, size, MAX_BYTES))
    if size < len(PNG_HEAD) + len(PNG_TAIL):
        abort("%s file %s is %d bytes, too small to be a PNG"
              % (role, path, size))
    try:
        with open(path, "rb") as handle:
            head = handle.read(len(PNG_HEAD))
            handle.seek(size - len(PNG_TAIL))
            tail = handle.read(len(PNG_TAIL))
    except OSError as exc:
        abort("cannot read %s file %s (%s)" % (role, path, exc))
    if head != PNG_HEAD:
        abort("%s file %s does not start with the PNG magic" % (role, path))
    if tail != PNG_TAIL:
        abort("%s file %s does not end with the IEND chunk" % (role, path))
    return size, stream_digest(path)


def confirm_delivery(source_size, source_digest, target):
    """Re-check the copy on disk and demand it match the source exactly.

    The copy is inspected from scratch (magic, IEND, size cap, digest)
    rather than trusting the bytes just written, so a short write or a
    disk hiccup cannot slip through. Returns (size, digest) of the copy.
    """
    target_size, target_digest = inspect_png(target, "copy")
    if target_size != source_size:
        abort("copy size %d does not match source size %d"
              % (target_size, source_size))
    if target_digest != source_digest:
        abort("copy digest does not match source digest")
    return target_size, target_digest


def deliver(source, target):
    """Copy source to target in blocks, then prove the copy is exact."""
    if os.path.exists(target):
        try:
            if os.path.samefile(source, target):
                abort("source and destination are the same file: %s" % target)
        except OSError as exc:
            abort("cannot compare source and destination (%s)" % exc)
    source_size, source_digest = inspect_png(source, "source")
    try:
        with open(source, "rb") as reader, open(target, "wb") as writer:
            while True:
                block = reader.read(BLOCK_BYTES)
                if not block:
                    break
                writer.write(block)
    except OSError as exc:
        abort("copy from %s to %s failed (%s)" % (source, target, exc))
    return confirm_delivery(source_size, source_digest, target)


def run():
    """Resolve paths, guard the output directory, ship the file."""
    here = os.path.dirname(os.path.abspath(__file__))
    source = os.path.join(here, SOURCE_NAME)
    if not os.path.isfile(source):
        abort("source image missing next to this script: %s" % source)
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "")
    if not out_dir:
        abort("MAKEFUN_OUTPUT_DIR is not set, no destination known")
    try:
        os.makedirs(out_dir, exist_ok=True)
    except OSError as exc:
        abort("cannot prepare output directory %s (%s)" % (out_dir, exc))
    if not os.path.isdir(out_dir):
        abort("output path is not a directory: %s" % out_dir)
    target = os.path.join(out_dir, DEST_NAME)
    size, _digest = deliver(source, target)
    print("shipped %s (%d bytes) to %s" % (DEST_NAME, size, target))


if __name__ == "__main__":
    run()
