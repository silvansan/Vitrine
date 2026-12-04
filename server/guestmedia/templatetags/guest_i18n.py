"""{% t "English text" name=value %}: the guest's language (context variable `lang`)."""
import json

from django import template
from django.utils.safestring import mark_safe

from .. import i18n

register = template.Library()


@register.simple_tag(takes_context=True)
def t(context, text, **values):
    return i18n.t(context.get("lang", "en"), text, **{k: v for k, v in values.items()})


@register.simple_tag(takes_context=True)
def t_catalog(context):
    """The dictionary for the page's script, as JSON (put in a <script type="application/json">)."""
    data = json.dumps(i18n.catalog(context.get("lang", "en")), ensure_ascii=False)
    return mark_safe(data.replace("<", "\\u003c"))
