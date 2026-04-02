# apps/helper/templatetags/lookup_tags.py
from django import template
from apps.helper.datatable import get_nested_attr

register = template.Library()

@register.filter
def nested(obj, path):
    """Usage: {{ obj|nested:'customer.name' }}"""
    return get_nested_attr(obj, path)

@register.filter
def lookup(data, key):
    """
    Access dict key or object attribute.
    Usage:
    {{ row|lookup:field_name }}
    """
    if isinstance(data, dict):
        return data.get(key)
    return getattr(data, key, None)

@register.filter
def dict_get(d, key):
    """Usage: {{ dict|dict_get:key }}"""
    try:
        return d.get(key, "")
    except Exception:
        return ""
