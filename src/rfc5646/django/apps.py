"""
Configure the optional language tag app.
"""

from django.apps import AppConfig


class LanguageTagsConfig(AppConfig):
    """
    Register the reusable tag model under a distinct app label.
    """

    name = 'rfc5646.django'
    label = 'rfc5646'
    verbose_name = 'Language tags'
