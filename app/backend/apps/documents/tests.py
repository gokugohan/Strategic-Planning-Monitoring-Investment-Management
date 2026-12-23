import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

from apps.documents.models import Document


def _upload(api_client, ministry_id, name="feasibility.pdf", content=b"%PDF-1.4 demo", **extra):
    data = {
        "title": "Feasibility study",
        "category": "feasibility",
        "ministry": ministry_id,
        "file": SimpleUploadedFile(name, content, content_type="application/pdf"),
    }
    data.update(extra)
    return api_client.post("/api/documents/", data, format="multipart")


@pytest.mark.django_db
def test_upload_creates_document_with_version_1(api_client, planner_user, ministries):
    api_client.force_authenticate(planner_user)
    resp = _upload(api_client, ministries["mpie"].id)
    assert resp.status_code == 201, resp.data
    assert resp.data["latest_version"] == 1
    assert resp.data["latest_filename"] == "feasibility.pdf"
    assert resp.data["version_count"] == 1
    doc = Document.objects.get(id=resp.data["id"])
    assert doc.uploaded_by == planner_user
    assert doc.versions.first().size > 0


@pytest.mark.django_db
def test_add_version_increments(api_client, planner_user, ministries):
    api_client.force_authenticate(planner_user)
    doc_id = _upload(api_client, ministries["mpie"].id).data["id"]
    resp = api_client.post(
        f"/api/documents/{doc_id}/versions/",
        {"file": SimpleUploadedFile("v2.pdf", b"%PDF-1.4 v2", content_type="application/pdf")},
        format="multipart",
    )
    assert resp.status_code == 201, resp.data
    assert resp.data["latest_version"] == 2
    assert resp.data["version_count"] == 2


@pytest.mark.django_db
def test_download_returns_file_content(api_client, planner_user, ministries):
    api_client.force_authenticate(planner_user)
    doc_id = _upload(api_client, ministries["mpie"].id, content=b"%PDF-1.4 hello").data["id"]
    resp = api_client.get(f"/api/documents/{doc_id}/download/")
    assert resp.status_code == 200
    body = b"".join(resp.streaming_content)
    assert body == b"%PDF-1.4 hello"


@pytest.mark.django_db
def test_documents_scoped_to_ministry(api_client, planner_user, ministries):
    api_client.force_authenticate(planner_user)
    _upload(api_client, ministries["mpie"].id, name="mpie.pdf")
    # a MoH document created directly
    Document.objects.create(title="MoH doc", ministry=ministries["moh"])
    resp = api_client.get("/api/documents/")
    assert resp.data["count"] == 1
    assert resp.data["results"][0]["ministry_name"] == "MPIE"


@pytest.mark.django_db
def test_entity_link_requires_both_fields(api_client, planner_user, ministries):
    api_client.force_authenticate(planner_user)
    resp = _upload(api_client, ministries["mpie"].id, entity_type="proposals.projectproposal")
    assert resp.status_code == 400


@pytest.mark.django_db
def test_list_versions(api_client, planner_user, ministries):
    api_client.force_authenticate(planner_user)
    doc_id = _upload(api_client, ministries["mpie"].id).data["id"]
    resp = api_client.get(f"/api/documents/{doc_id}/versions/")
    assert resp.status_code == 200
    assert len(resp.data) == 1
    assert resp.data[0]["version"] == 1


@pytest.mark.django_db
def test_upload_rejects_disallowed_file_type(api_client, planner_user, ministries):
    api_client.force_authenticate(planner_user)
    resp = _upload(api_client, ministries["mpie"].id, name="payload.html", content=b"<script>x</script>")
    assert resp.status_code == 400
    assert "not allowed" in str(resp.data["file"])
    assert not Document.objects.exists()


@pytest.mark.django_db
def test_upload_rejects_oversized_file(api_client, planner_user, ministries, settings):
    settings.DOCUMENT_MAX_UPLOAD_MB = 1
    api_client.force_authenticate(planner_user)
    resp = _upload(api_client, ministries["mpie"].id, content=b"x" * (1024 * 1024 + 1))
    assert resp.status_code == 400
    assert "1 MB" in str(resp.data["file"])


@pytest.mark.django_db
def test_new_version_is_validated_too(api_client, planner_user, ministries):
    api_client.force_authenticate(planner_user)
    doc_id = _upload(api_client, ministries["mpie"].id).data["id"]
    resp = api_client.post(
        f"/api/documents/{doc_id}/versions/",
        {"file": SimpleUploadedFile("run.exe", b"MZ", content_type="application/octet-stream")},
        format="multipart",
    )
    assert resp.status_code == 400


@pytest.mark.django_db
def test_upload_into_other_ministry_refused(api_client, planner_user, ministries):
    api_client.force_authenticate(planner_user)
    resp = _upload(api_client, ministries["moh"].id)
    assert resp.status_code == 403
    assert not Document.objects.exists()
