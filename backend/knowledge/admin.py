from django.contrib import admin

from .models import KbDocument


@admin.register(KbDocument)
class KbDocumentAdmin(admin.ModelAdmin):
    list_display = ('title', 'original_name', 'ext', 'size', 'ingested', 'chunk_count', 'created_at')
    list_filter = ('ingested', 'ext')
    search_fields = ('title', 'original_name')
    readonly_fields = ('created_at', 'updated_at')
