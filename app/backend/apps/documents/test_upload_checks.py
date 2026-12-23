import io
import socket
import threading
import zipfile

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.exceptions import ValidationError

from apps.common.uploads import check_upload
from apps.planning.models import StrategicGoal

ALLOWED = {"pdf", "docx", "png", "txt", "zip"}


def _zip(*names):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as z:
        for name in names:
            z.writestr(name, "x")
    return buffer.getvalue()


def _check(name, content):
    return check_upload(SimpleUploadedFile(name, content), ALLOWED, 1)


@pytest.mark.parametrize(
    "name, content",
    [
        ("a.pdf", b"%PDF-1.7 x"),
        ("a.docx", _zip("[Content_Types].xml", "word/document.xml")),
        ("a.png", b"\x89PNG\r\n\x1a\nxx"),
        ("a.txt", "olá".encode()),
        ("a.zip", _zip("map.shp")),
    ],
)
def test_genuine_files_pass_and_are_rewound(name, content):
    assert _check(name, content).read() == content


@pytest.mark.parametrize(
    "name, content",
    [
        ("a.pdf", b"MZ\x90\x00 program"),
        ("a.png", b"<svg onload=x>"),
        ("a.docx", _zip("other.xml")),
        ("a.docx", _zip("word/document.xml", "word/vbaProject.bin")),
        ("a.docx", b"PK\x03\x04 broken"),
        ("a.zip", _zip("setup.exe")),
        ("a.txt", b"\x00\x01"),
    ],
)
def test_disguised_files_are_refused(name, content):
    with pytest.raises(ValidationError):
        _check(name, content)


def _scanner(answer):
    """A stand-in for ClamAV that reads one stream and gives ``answer``."""
    server = socket.create_server(("127.0.0.1", 0))

    def run():
        conn, _ = server.accept()
        with conn:
            data = b""
            while not data.endswith(b"\0\0\0\0"):
                data += conn.recv(4096)
            conn.sendall(answer)
        server.close()

    threading.Thread(target=run, daemon=True).start()
    return f"127.0.0.1:{server.getsockname()[1]}"


def test_virus_scan(settings):
    settings.CLAMAV_ADDRESS = _scanner(b"stream: OK\0")
    assert _check("a.pdf", b"%PDF-1.7 x")
    settings.CLAMAV_ADDRESS = _scanner(b"stream: Eicar-Test-Signature FOUND\0")
    with pytest.raises(ValidationError, match="virus was found"):
        _check("a.pdf", b"%PDF-1.7 x")
    settings.CLAMAV_ADDRESS = "127.0.0.1:1"  # nothing there: refuse, do not store
    with pytest.raises(ValidationError, match="could not be checked"):
        _check("a.pdf", b"%PDF-1.7 x")


@pytest.mark.django_db
def test_documents_link_only_to_records_the_person_can_read(api_client, planner_user, ministries):
    api_client.force_authenticate(planner_user)
    mine = StrategicGoal.objects.create(title="Mine", ministry=ministries["mpie"])
    other = StrategicGoal.objects.create(title="Other", ministry=ministries["moh"])

    def attach(entity_type, pk):
        return api_client.post(
            "/api/documents/",
            {
                "title": "D",
                "ministry": ministries["mpie"].pk,
                "entity_type": entity_type,
                "entity_id": pk,
                "file": SimpleUploadedFile("a.pdf", b"%PDF-1.7 x"),
            },
            format="multipart",
        ).status_code

    assert attach("planning.strategicgoal", mine.pk) == 201
    assert attach("planning.strategicgoal", other.pk) == 400
    assert attach("accounts.user", planner_user.pk) == 400
