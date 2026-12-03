import hashlib

import pytest
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile

from core.files.models import FileObject
from core.files.services import file_object_create, file_object_delete
from core.files.services.upload import _media_type
from core.files.targets import FileTarget, register_file_target
from core.users.models import User


def _user(*, username: str, email: str, phone: int, staff: bool = False) -> User:
    return User.objects.create_user(
        username=username,
        email=email,
        password="NotAWeakPassw0rd!",
        phone_number=phone,
        is_staff=staff,
        is_superuser=staff,
    )


def _pdf(*, name: str = "note.pdf") -> SimpleUploadedFile:
    return SimpleUploadedFile(name, b"%PDF-1.4 test", content_type="application/pdf")


@pytest.mark.django_db
class FileObjectCreateTests:
    def test_upload_maps_user_resource_to_content_type(self):
        user = _user(username="file_owner", email="file_owner@example.com", phone=251911000101)
        row = file_object_create(
            user=user,
            upload=_pdf(),
            resource="user",
            field="file",
            object_id=user.id,
        )
        assert row.resource == "user"
        assert row.field == "file"
        assert row.object_id == user.id
        assert row.content_type.app_label == "users"
        assert row.content_type.model == "user"
        assert row.filename == "note.pdf"
        assert row.media_type == "application/pdf"
        assert row.size > 0
        assert row.file.name
        assert FileObject.objects.filter(pk=row.id).count() == 1

    def test_unknown_resource_rejected(self):
        user = _user(username="file_bad", email="file_bad@example.com", phone=251911000102)
        with pytest.raises(ValidationError):
            file_object_create(
                user=user,
                upload=_pdf(),
                resource="nope",
                field="file",
                object_id=user.id,
            )

    def test_non_staff_cannot_attach_to_other_user(self):
        owner = _user(username="file_a", email="file_a@example.com", phone=251911000103)
        other = _user(username="file_b", email="file_b@example.com", phone=251911000104)
        with pytest.raises(ValidationError):
            file_object_create(
                user=owner,
                upload=_pdf(),
                resource="user",
                field="file",
                object_id=other.id,
            )

    def test_staff_can_attach_to_other_user(self):
        staff = _user(username="file_staff", email="file_staff@example.com", phone=251911000105, staff=True)
        other = _user(username="file_target", email="file_target@example.com", phone=251911000106)
        row = file_object_create(
            user=staff,
            upload=_pdf(),
            resource="user",
            field="file",
            object_id=other.id,
        )
        assert row.object_id == other.id
        assert row.created_by_id == staff.id

    def test_disallowed_media_type(self, settings):
        settings.FILE_ALLOWED_TYPES = ["application/pdf"]
        user = _user(username="file_mime", email="file_mime@example.com", phone=251911000107)
        upload = SimpleUploadedFile("note.txt", b"hello", content_type="text/plain")
        with pytest.raises(ValidationError) as exc:
            file_object_create(
                user=user,
                upload=upload,
                resource="user",
                field="file",
                object_id=user.id,
            )
        assert exc.value.error_dict["file"][0].code == "file_type_not_allowed"

    def test_executable_rejected(self):
        user = _user(username="file_exe", email="file_exe@example.com", phone=251911000114)
        upload = SimpleUploadedFile("malware.exe", b"MZ\x90\x00", content_type="application/x-msdownload")
        with pytest.raises(ValidationError) as exc:
            file_object_create(
                user=user,
                upload=upload,
                resource="user",
                field="file",
                object_id=user.id,
            )
        assert exc.value.error_dict["file"][0].code == "file_type_not_allowed"

    def test_target_without_types_inherits_expanded_allowlist(self):
        register_file_target(
            FileTarget(resource="test_target", field="attachment", model=User, replace=False),
        )
        user = _user(username="file_unrestricted", email="file_unrestricted@example.com", phone=251911000115)
        samples = [
            (
                "report.docx",
                b"PK\x03\x04",
                "application/octet-stream",
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            ),
            (
                "sheet.xlsx",
                b"PK\x03\x04",
                "application/octet-stream",
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            ),
            ("data.csv", b"col1,col2", "text/csv", "text/csv"),
            ("archive.zip", b"PK\x03\x04", "application/zip", "application/zip"),
            ("photo.heic", b"ftypheic", "image/heic", "image/heic"),
        ]
        for filename, content, ctype, expected_mime in samples:
            upload = SimpleUploadedFile(filename, content, content_type=ctype)
            row = file_object_create(
                user=user,
                upload=upload,
                resource="test_target",
                field="attachment",
                object_id=user.id,
            )
            assert row.media_type == expected_mime
            assert row.filename == filename

    def test_target_specific_types_override_global_allowlist(self):
        user = _user(username="file_override", email="file_override@example.com", phone=251911000116)
        upload = SimpleUploadedFile(
            "doc.docx",
            b"PK\x03\x04",
            content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        )
        with pytest.raises(ValidationError) as exc:
            file_object_create(
                user=user,
                upload=upload,
                resource="user",
                field="file",
                object_id=user.id,
            )
        assert exc.value.error_dict["file"][0].code == "file_type_not_allowed"

    def test_multiple_uploads_to_same_record_allowed(self):
        register_file_target(
            FileTarget(resource="test_multi", field="attachment", model=User, replace=False),
        )
        user = _user(username="file_multi", email="file_multi@example.com", phone=251911000117)
        upload1 = SimpleUploadedFile("file1.pdf", b"%PDF-1.4 1", content_type="application/pdf")
        upload2 = SimpleUploadedFile("file2.pdf", b"%PDF-1.4 2", content_type="application/pdf")
        row1 = file_object_create(
            user=user,
            upload=upload1,
            resource="test_multi",
            field="attachment",
            object_id=user.id,
        )
        row2 = file_object_create(
            user=user,
            upload=upload2,
            resource="test_multi",
            field="attachment",
            object_id=user.id,
        )
        assert row1.id != row2.id
        assert FileObject.objects.filter(object_id=user.id, resource="test_multi").count() == 2

    def test_delete_soft_hides_row(self):
        user = _user(username="file_del", email="file_del@example.com", phone=251911000108)
        row = file_object_create(
            user=user,
            upload=_pdf(),
            resource="user",
            field="file",
            object_id=user.id,
        )
        file_object_delete(file_id=row.id, user=user)
        row.refresh_from_db()
        assert row.deleted_at is not None

    def test_serializer_returns_storage_url_not_key(self):
        from core.files.serializers import FileObjectSerializer

        user = _user(username="file_url", email="file_url@example.com", phone=251911000109)
        row = file_object_create(
            user=user,
            upload=_pdf(),
            resource="user",
            field="file",
            object_id=user.id,
        )
        data = FileObjectSerializer(row).data
        assert "key" not in data
        assert data["url"] == row.file.url


class _FakeClamd:
    def __init__(self, reply: bytes):
        self.reply = reply

    def __enter__(self):
        return self

    def __exit__(self, *exc) -> bool:
        return False

    def sendall(self, data: bytes) -> None:
        pass

    def recv(self, size: int) -> bytes:
        reply, self.reply = self.reply, b""
        return reply


def _clamd(monkeypatch, *, reply: bytes | None) -> None:
    def connect(*args, **kwargs):
        if reply is None:
            raise ConnectionRefusedError
        return _FakeClamd(reply)

    monkeypatch.setattr("core.files.adapters.clamav.socket.create_connection", connect)


def _upload_own_file(*, user: User) -> FileObject:
    return file_object_create(user=user, upload=_pdf(), resource="user", field="file", object_id=user.id)


@pytest.mark.django_db
class FileObjectScanTests:
    def test_clean_upload_is_saved_with_hash(self, settings, monkeypatch):
        settings.CLAMAV_ENABLED = True
        _clamd(monkeypatch, reply=b"stream: OK\0")
        user = _user(username="scan_ok", email="scan_ok@example.com", phone=251911000110)
        row = _upload_own_file(user=user)
        assert row.content_hash == hashlib.sha256(b"%PDF-1.4 test").hexdigest()

    def test_infected_upload_is_rejected(self, settings, monkeypatch):
        settings.CLAMAV_ENABLED = True
        _clamd(monkeypatch, reply=b"stream: Eicar-Test-Signature FOUND\0")
        user = _user(username="scan_bad", email="scan_bad@example.com", phone=251911000111)
        with pytest.raises(ValidationError):
            _upload_own_file(user=user)
        assert not FileObject.objects.filter(object_id=user.id).exists()

    def test_upload_is_rejected_when_clamd_is_down(self, settings, monkeypatch):
        settings.CLAMAV_ENABLED = True
        _clamd(monkeypatch, reply=None)
        user = _user(username="scan_down", email="scan_down@example.com", phone=251911000112)
        with pytest.raises(ValidationError):
            _upload_own_file(user=user)

    def test_scan_is_skipped_when_disabled(self, settings, monkeypatch):
        settings.CLAMAV_ENABLED = False
        _clamd(monkeypatch, reply=None)
        user = _user(username="scan_off", email="scan_off@example.com", phone=251911000113)
        row = _upload_own_file(user=user)
        assert row.content_hash


class MediaTypeResolutionTests:
    def test_docx_with_octet_stream_resolved(self):
        upload = SimpleUploadedFile("report.docx", b"PK", content_type="application/octet-stream")
        assert _media_type(upload=upload) == ("application/vnd.openxmlformats-officedocument.wordprocessingml.document")

    def test_xlsx_with_octet_stream_resolved(self):
        upload = SimpleUploadedFile("sheet.xlsx", b"PK", content_type="application/octet-stream")
        assert _media_type(upload=upload) == ("application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

    def test_heic_with_octet_stream_resolved(self):
        upload = SimpleUploadedFile("photo.heic", b"ftypheic", content_type="application/octet-stream")
        assert _media_type(upload=upload) == "image/heic"

    def test_heif_alias_normalized_to_heic(self):
        upload = SimpleUploadedFile("photo.heic", b"ftypheic", content_type="image/heif")
        assert _media_type(upload=upload) == "image/heic"

    def test_jpg_alias_normalized_to_jpeg(self):
        upload = SimpleUploadedFile("photo.jpg", b"\xff\xd8", content_type="image/jpg")
        assert _media_type(upload=upload) == "image/jpeg"

    def test_zip_compressed_alias_normalized(self):
        upload = SimpleUploadedFile("bundle.zip", b"PK", content_type="application/x-zip-compressed")
        assert _media_type(upload=upload) == "application/zip"

    def test_csv_with_octet_stream_resolved(self):
        upload = SimpleUploadedFile("data.csv", b"a,b", content_type="application/octet-stream")
        assert _media_type(upload=upload) == "text/csv"

    def test_doc_with_octet_stream_resolved(self):
        upload = SimpleUploadedFile("doc.doc", b"\xd0\xcf", content_type="application/octet-stream")
        assert _media_type(upload=upload) == "application/msword"

    def test_unknown_extension_with_octet_stream_stays_octet_stream(self):
        upload = SimpleUploadedFile("blob.unknown_ext_xyz", b"\x00\x01", content_type="application/octet-stream")
        assert _media_type(upload=upload) == "application/octet-stream"
