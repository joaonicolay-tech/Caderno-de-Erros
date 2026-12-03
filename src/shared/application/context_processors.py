"""Template context processors for shared application identity."""

from django.http import HttpRequest

from .version import PRODUCT_VERSION


def product_identity(request: HttpRequest) -> dict[str, str]:
    """Expose the canonical human-facing product version to shared templates."""
    del request
    return {"product_version": PRODUCT_VERSION, "product_route": "Mesa de Estudos"}


def navigation(request: HttpRequest) -> dict[str, object]:
    """Describe the current location without querying or changing study data."""
    match = request.resolver_match
    view = match.view_name if match else ""
    namespace = match.namespace if match else ""
    exact_pages = {
        "accounts:home": "home",
        "accounts:priority": "priority",
        "questions:list": "questions",
        "questions:quick-entry": "new_question",
        "reviews:queue": "reviews",
        "taxonomy:index": "taxonomy",
        "categories:list": "categories",
        "accounts:settings": "settings",
        "data-management:portability": "data",
    }
    section = exact_pages.get(view) or {
        "questions": "questions",
        "search": "questions",
        "attempts": "questions",
        "reviews": "reviews",
        "taxonomy": "taxonomy",
        "categories": "categories",
    }.get(namespace)
    current = {section: "page" if view in exact_pages else "location"} if section else {}
    return {
        "workspace_navigation": bool(view) and view != "accounts:initial-setup",
        "nav_current": current,
    }
