from django.contrib import admin

from core.files.models import FileObject, PendingStorageObject

admin.site.register([FileObject, PendingStorageObject])
