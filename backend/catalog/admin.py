"""Django admin registration for curated Bookmoth catalog entries and search logs."""

from django.contrib import admin

from catalog.models import CuratedResource, SearchLog


@admin.register(CuratedResource)
class CuratedResourceAdmin(admin.ModelAdmin):
    list_display = ("title", "source_name", "type", "subject", "license_label", "access", "is_active")
    list_filter = ("type", "source_name", "access", "is_active", "subject")
    search_fields = ("title", "subject", "source_name", "slug_id", "description")
    ordering = ("source_name", "title")


@admin.register(SearchLog)
class SearchLogAdmin(admin.ModelAdmin):
    list_display = ("query", "search_count", "last_searched_at")
    search_fields = ("query",)
    ordering = ("-search_count", "-last_searched_at")
