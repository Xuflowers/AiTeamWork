"""poems 后台 —— 演示时可在 Django Admin 里直接维护诗词库"""
from django.contrib import admin

from .models import Poem


@admin.register(Poem)
class PoemAdmin(admin.ModelAdmin):
    list_display = ('id', 'title', 'poet', 'dynasty', 'tag_preview', 'updated_at')
    list_filter = ('dynasty',)
    search_fields = ('title', 'content', 'poet__name')
    autocomplete_fields = ()
    raw_id_fields = ('poet',)
    date_hierarchy = 'created_at'
    ordering = ('-created_at',)

    @admin.display(description='标签')
    def tag_preview(self, obj):
        return '、'.join(obj.tags) if obj.tags else '-'
