from django.contrib import admin

from core.common.models.idempotency import IdempotencyRecord

admin.site.register([IdempotencyRecord])
