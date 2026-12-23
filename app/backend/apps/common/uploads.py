"""Checks of uploaded files: size, type, real content, and viruses.

The file name says what a file claims to be; its first bytes say what it is.
Both must agree, so a program renamed to .pdf is refused.
"""

import os
import socket
import struct
import zipfile

from django.conf import settings
from rest_framework import serializers

_OLE = (b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1",)
_ZIP = (b"PK\x03\x04", b"PK\x05\x06")
_SIGNATURES = {
    "png": (b"\x89PNG\r\n\x1a\n",),
    "jpg": (b"\xff\xd8\xff",),
    "jpeg": (b"\xff\xd8\xff",),
    **dict.fromkeys(("doc", "xls", "ppt"), _OLE),
    **dict.fromkeys(("docx", "xlsx", "pptx", "odt", "ods", "kmz", "zip"), _ZIP),
}
_TEXT = {"txt", "csv", "geojson", "kml"}
# Something every document of the type has inside its ZIP container.
_MEMBER = {
    "docx": "word/", "xlsx": "xl/", "pptx": "ppt/", "odt": "content.xml", "ods": "content.xml",
}
_PROGRAMS = {
    "exe", "dll", "com", "scr", "msi", "bat", "cmd", "ps1", "vbs", "js", "jse", "wsf", "hta",
    "jar", "sh", "lnk", "docm", "xlsm", "pptm", "dotm", "xltm",
}


def extension(name: str) -> str:
    return os.path.splitext(name or "")[1].lower().lstrip(".")


# A small ZIP can unpack to something that fills the memory of the server.
_MAX_MEMBERS = 10_000
_MAX_EXPANSION = 20  # times the size limit of the upload


def _content_matches(upload, ext: str, max_unpacked: int) -> bool:
    upload.seek(0)
    head = upload.read(1024)
    if ext == "pdf":
        return b"%PDF-" in head
    if ext in _TEXT:
        return b"\x00" not in head
    if ext in _SIGNATURES and not head.startswith(_SIGNATURES[ext]):
        return False
    if _SIGNATURES.get(ext) is _ZIP:
        upload.seek(0)
        try:
            members = zipfile.ZipFile(upload).infolist()
        except zipfile.BadZipFile:
            return False
        if len(members) > _MAX_MEMBERS or sum(m.file_size for m in members) > max_unpacked:
            raise serializers.ValidationError("The unpacked content of this file is too large.")
        names = [m.filename for m in members]
        if any(extension(n) in _PROGRAMS or n.endswith("vbaProject.bin") for n in names):
            raise serializers.ValidationError("Files that contain programs or macros are not allowed.")
        member = _MEMBER.get(ext)
        return member is None or any(n.startswith(member) for n in names)
    return True


def scan_for_viruses(upload) -> None:
    """Send the file to ClamAV when CLAMAV_ADDRESS (host:port) is set. Without
    an answer the file is refused: an unchecked file must not be stored."""
    if not settings.CLAMAV_ADDRESS:
        return
    host, _, port = settings.CLAMAV_ADDRESS.partition(":")
    upload.seek(0)
    try:
        with socket.create_connection((host, int(port or 3310)), timeout=30) as conn:
            conn.sendall(b"zINSTREAM\0")
            for chunk in iter(lambda: upload.read(64 * 1024), b""):
                conn.sendall(struct.pack(">I", len(chunk)) + chunk)
            conn.sendall(struct.pack(">I", 0))
            answer = conn.recv(4096).rstrip(b"\0").decode(errors="replace")
    except OSError as exc:
        raise serializers.ValidationError(
            "The file could not be checked for viruses. Try again later."
        ) from exc
    if answer.endswith("FOUND"):
        raise serializers.ValidationError("A virus was found in this file. It was not stored.")
    if not answer.endswith("OK"):
        raise serializers.ValidationError(
            "The file could not be checked for viruses. Try again later."
        )


def check_upload(upload, allowed, max_mb: int):
    """Raise a ValidationError unless the file is acceptable; returns the file."""
    if upload.size > max_mb * 1024 * 1024:
        raise serializers.ValidationError(f"File is larger than the {max_mb} MB limit.")
    ext = extension(upload.name)
    if ext not in allowed:
        listed = ", ".join(sorted(allowed))
        raise serializers.ValidationError(f"File type '.{ext}' is not allowed. Allowed: {listed}.")
    if not _content_matches(upload, ext, max_mb * 1024 * 1024 * _MAX_EXPANSION):
        raise serializers.ValidationError(f"The content of this file is not a valid .{ext} file.")
    scan_for_viruses(upload)
    upload.seek(0)
    return upload
