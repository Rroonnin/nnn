from django import template

register = template.Library()

@register.inclusion_tag("components/detail_row.html")
def detail(label, value=None, href=None, href_text=None, btn_class="btn btn-sm btn-outline-primary", target=None):
    return {
        "label": label,
        "value": value,
        "href": href,
        "href_text": href_text,
        "btn_class": btn_class,
        "target": target,
    }
