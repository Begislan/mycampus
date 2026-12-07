from django import template

register = template.Library()


@register.filter
def initials(user):
    name = (user.get_full_name() or user.username).split()
    return "".join(w[0] for w in name[:2]).upper() or "?"


@register.filter
def hue(pk):
    return (int(pk) * 137) % 360


@register.filter
def fullname(user):
    return user.get_full_name() or user.username
