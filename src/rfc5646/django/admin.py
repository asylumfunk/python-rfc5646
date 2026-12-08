"""
Browse and filter stored language tags.
"""

from django.contrib import admin

from rfc5646.django.models import LanguageTag


@admin.register(LanguageTag)
class LanguageTagAdmin(admin.ModelAdmin):
    """
    Provide exact tag search and component filters.
    """

    list_display = ('tag', 'language', 'script', 'region')
    search_fields = ('=tag',)
    list_filter = ('language', 'script', 'region')
