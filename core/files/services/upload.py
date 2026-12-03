from __future__ import annotations

import hashlib
import mimetypes
from pathlib import Path
from uuid import UUID

from django.conf import settings
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import UploadedFile
from django.db import transaction

from core.files.adapters.clamav import clamav_scan
from core.files.models import FileObject
from core.files.targets import FileTarget, get_file_target
from core.security.services import user_has_permission
from core.users.models import User

EXTENSION_MEDIA_TYPES: dict[str, str] = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
    ".heic": "image/heic",
    ".pdf": "application/pdf",
    ".doc": "application/msword",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".xls": "application/vnd.ms-excel",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".csv": "text/csv",
    ".zip": "application/zip",
}

MEDIA_TYPE_ALIASES: dict[str, str] = {
    "image/jpg": "image/jpeg",
    "image/heif": "image/heic",
    "application/x-zip-compressed": "application/zip",
    "application/x-zip": "application/zip",
    "text/comma-separated-values": "text/csv",
}


def _normalize_media_type(media_type: str) -> str:
    cleaned = media_type.split(";")[0].strip().lower()
    return MEDIA_TYPE_ALIASES.get(cleaned, cleaned)


def _basename(name: str) -> str:
    cleaned = Path(name.replace("\\", "/")).name.strip()
    if not cleaned or cleaned in {".", ".."}:
        return "upload"
    return cleaned[:255]


def _media_type(*, upload: UploadedFile) -> str:
    raw = _normalize_media_type(getattr(upload, "content_type", None) or "")
    if raw and raw != "application/octet-stream":
        return raw

    filename = upload.name or ""
    ext = Path(filename.replace("\\", "/")).suffix.lower()
    if ext in EXTENSION_MEDIA_TYPES:
        return EXTENSION_MEDIA_TYPES[ext]

    guessed, _ = mimetypes.guess_type(filename)
    if guessed:
        return _normalize_media_type(guessed)
    return "application/octet-stream"


def _content_hash(*, upload: UploadedFile) -> str:
    digest = hashlib.sha256()
    for chunk in upload.chunks():
        digest.update(chunk)
    upload.seek(0)
    return digest.hexdigest()


def _allowed_types(target: FileTarget) -> set[str]:
    if target.types:
        return {item.lower() for item in target.types}
    return {item.lower() for item in getattr(settings, "FILE_ALLOWED_TYPES", ())}


def _assert_can_attach(*, user: User, target: FileTarget, instance) -> None:
    if user_has_permission(user=user, action="files:file:attach_any"):
        return
    if target.model is User and instance.pk == user.pk:
        return
    owner_id = getattr(instance, "created_by_id", None)
    if owner_id is not None and owner_id == user.pk:
        return
    raise ValidationError({"object_id": "You cannot attach a file to this record."})


def file_object_create(
    *,
    user: User,
    upload: UploadedFile,
    resource: str,
    field: str,
    object_id: UUID,
    caller_authorized: bool = False,
    content_scanned: bool = False,
    file_id: UUID | None = None,
    storage_name: str | None = None,
    prewritten: bool = False,
    size_checked: bool = False,
) -> FileObject:
    if not getattr(settings, "FILES_ENABLED", True):
        raise ValidationError({"file": "File uploads are disabled."})

    target = get_file_target(resource=resource, field=field)
    try:
        instance = target.model.objects.get(pk=object_id)
    except target.model.DoesNotExist as exc:
        raise ValidationError({"object_id": "Record not found."}) from exc

    if not caller_authorized:
        _assert_can_attach(user=user, target=target, instance=instance)

    size = int(getattr(upload, "size", 0) or 0)
    max_bytes = int(getattr(settings, "FILE_MAX_BYTES", 10 * 1024 * 1024))
    if not size_checked:
        if size <= 0:
            raise ValidationError({"file": "Empty file."})
        if size > max_bytes:
            raise ValidationError({"file": "File exceeds max size."})

    media_type = _media_type(upload=upload)
    allowed = _allowed_types(target)
    if allowed and media_type not in allowed:
        raise ValidationError(
            {"file": ValidationError(f"Content type {media_type} not allowed.", code="file_type_not_allowed")},
            code="file_type_not_allowed",
        )

    if not content_scanned and getattr(settings, "CLAMAV_ENABLED", False):
        clamav_scan(upload=upload)
    content_hash = _content_hash(upload=upload)

    content_type = ContentType.objects.get_for_model(target.model)
    filename = _basename(upload.name or "")
    driver = str(getattr(settings, "STORAGE_DRIVER", "") or "local")

    with transaction.atomic():
        if target.replace:
            previous = FileObject.objects.filter(
                content_type=content_type,
                object_id=instance.pk,
                field=target.field,
                deleted_at__isnull=True,
            )
            for row in previous:
                row.delete(user=user)

        obj = FileObject(
            filename=filename,
            media_type=media_type,
            size=size,
            content_hash=content_hash,
            driver=driver,
            resource=target.resource,
            field=target.field,
            content_type=content_type,
            object_id=instance.pk,
            created_by=user,
        )
        if file_id is not None:
            obj.id = file_id
        if prewritten:
            if not storage_name:
                raise ValidationError({"file": "Prewritten storage name is required."})
            obj.file.name = storage_name
        else:
            obj.file = upload
        obj.full_clean()
        obj.save()
        if target.after_create is not None:
            target.after_create(instance=instance, user=user, file_object=obj)
        return obj
