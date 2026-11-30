"""Catalog database models for curated legal resources and search analytics."""

from django.db import models


class CuratedResource(models.Model):
    """
    Locally curated legal book, textbook, comic, or learning resource.

    Used for high-value sources without stable public search APIs (such as OpenStax
    textbooks) and comic archives where scraping is disallowed by robots.txt/WAF.
    """

    TYPE_CHOICES = [
        ("book", "Book"),
        ("comic", "Comic"),
        ("textbook", "Textbook"),
        ("paper", "Research Paper"),
    ]

    ACCESS_CHOICES = [
        ("direct", "Direct Download"),
        ("account_required", "Free Account Required"),
        ("read_online", "Read / Learn Online"),
    ]

    slug_id = models.CharField(max_length=120, unique=True)
    title = models.CharField(max_length=300, db_index=True)
    authors = models.JSONField(default=list, blank=True)
    subject = models.CharField(max_length=120, blank=True, db_index=True)
    year = models.IntegerField(null=True, blank=True)
    language = models.CharField(max_length=16, default="en")
    type = models.CharField(max_length=20, choices=TYPE_CHOICES, default="textbook", db_index=True)
    source_slug = models.CharField(max_length=60, db_index=True)
    source_name = models.CharField(max_length=120)
    license_label = models.CharField(max_length=120, default="CC BY 4.0")
    attribution = models.CharField(max_length=300, blank=True)
    cover_url = models.URLField(max_length=500, blank=True)
    description = models.TextField(blank=True)
    pdf_url = models.URLField(max_length=500, blank=True)
    read_url = models.URLField(max_length=500, blank=True)
    access = models.CharField(max_length=30, choices=ACCESS_CHOICES, default="direct")
    badge = models.CharField(max_length=80, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["title"]

    def __str__(self) -> str:
        return f"{self.title} ({self.source_name})"


class SearchLog(models.Model):
    """Lightweight privacy-safe search query counter for popular searches & analytics."""

    query = models.CharField(max_length=200, unique=True, db_index=True)
    search_count = models.PositiveIntegerField(default=1)
    last_searched_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-search_count", "-last_searched_at"]

    def __str__(self) -> str:
        return f"{self.query} ({self.search_count})"
