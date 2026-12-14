from django import template

from website.utils.images import variant_name

register = template.Library()


@register.filter
def optimized(field, width):
    if not field:
        return ""
    try:
        name = variant_name(field, width)
        if field.storage.exists(name):
            return field.storage.url(name)
    except OSError:
        pass
    return field.url
