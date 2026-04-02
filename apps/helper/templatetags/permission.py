from django import template

register = template.Library()

@register.filter
def has_perm_var(user, perm_name):
    if not perm_name:
        return True
    return user.has_perm(perm_name)