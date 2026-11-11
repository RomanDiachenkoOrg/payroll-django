from decimal import Decimal, InvalidOperation

from django import forms, template
from django.utils.html import format_html

register = template.Library()


@register.filter
def bs(field):
    """Render a bound field's widget with the right Bootstrap class."""
    widget = field.field.widget
    if isinstance(widget, forms.CheckboxInput):
        css = "form-check-input"
    elif isinstance(widget, (forms.Select, forms.SelectMultiple)):
        css = "form-select"
    else:
        css = "form-control"
    if field.errors:
        css += " is-invalid"
    existing = widget.attrs.get("class", "")
    return field.as_widget(attrs={"class": f"{existing} {css}".strip()})


@register.filter
def is_checkbox(field):
    return isinstance(field.field.widget, forms.CheckboxInput)


@register.filter
def usd(value):
    if value in (None, ""):
        return "-"
    try:
        amount = Decimal(value)
    except (InvalidOperation, TypeError, ValueError):
        return value
    sign = "-" if amount < 0 else ""
    return f"{sign}${abs(amount):,.2f}"


@register.filter
def percent(value):
    try:
        return f"{Decimal(value) * 100:.2f}%"
    except (InvalidOperation, TypeError, ValueError):
        return value


STATUS_COLORS = {
    "ACTIVE": "success",
    "INACTIVE": "secondary",
    "DRAFT": "secondary",
    "SUBMITTED": "warning",
    "APPROVED": "success",
    "REJECTED": "danger",
    "CALCULATED": "info",
    "PAID": "primary",
}


@register.simple_tag
def status_badge(status, label=None):
    color = STATUS_COLORS.get(status, "light")
    text_class = " text-dark" if color in ("warning", "info", "light") else ""
    return format_html('<span class="badge bg-{}{}">{}</span>', color, text_class, label or status.title())


@register.simple_tag(takes_context=True)
def sort_link(context, key, label):
    request = context["request"]
    params = request.GET.copy()
    current = params.get("sort", "name")
    new = f"-{key}" if current == key else key
    params["sort"] = new
    params.pop("page", None)
    arrow = ""
    if current == key:
        arrow = " ▲"
    elif current == f"-{key}":
        arrow = " ▼"
    return format_html('<a href="?{}" class="link-dark text-decoration-none">{}{}</a>', params.urlencode(), label, arrow)
