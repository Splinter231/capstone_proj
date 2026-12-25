"""Reads an uploaded .java file or ZIP archive in memory (FR-01).

Nothing is unpacked to disk, so an archive cannot write outside its
folder, and the code is gone when the request ends (NFR-05).
"""

import io
import zipfile
import zlib
from pathlib import PurePosixPath

MAX_UPLOAD = 50 * 1024 * 1024  # BR-01
MAX_UNPACKED = 200 * 1024 * 1024  # protects against ZIP bombs


class BadUpload(ValueError):
    """The upload cannot be analysed; the message is shown to the user."""


def load_upload(name: str, content: bytes) -> dict[str, bytes]:
    """Java files of the upload: {path: source}."""
    if len(content) > MAX_UPLOAD:
        raise BadUpload("The file is larger than 50 MB.")
    if name.lower().endswith(".java"):
        if not content.strip():
            raise BadUpload("The file is empty.")
        return {PurePosixPath(name.replace("\\", "/")).name: content}
    if name.lower().endswith(".zip"):
        return _read_archive(content)
    raise BadUpload("Upload a .java file or a .zip archive.")


def _read_archive(content: bytes) -> dict[str, bytes]:
    files: dict[str, bytes] = {}
    left = MAX_UNPACKED
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            for entry in archive.infolist():
                if entry.is_dir() or not entry.filename.lower().endswith(".java"):
                    continue
                with archive.open(entry) as file:
                    # read by the real size, the size in the header can be false
                    source = file.read(left + 1)
                left -= len(source)
                if left < 0:
                    raise BadUpload("The archive is larger than 200 MB after unpacking.")
                files[entry.filename] = source
    except (zipfile.BadZipFile, zlib.error, NotImplementedError, RuntimeError, EOFError):
        raise BadUpload("The archive is damaged or protected with a password.") from None
    if not files:
        raise BadUpload("The archive has no .java files.")
    return files
