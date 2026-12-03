"""Mesa de Estudos: shared location, theme contract and actual palette contrast."""

import re
from pathlib import Path

import pytest
from django.template.loader import render_to_string
from django.test import RequestFactory
from django.urls import resolve

from shared.application.context_processors import navigation

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize(
    ("path", "section", "current"),
    [
        ("/", "home", "page"),
        ("/questions/", "questions", "page"),
        ("/questions/new/", "new_question", "page"),
        ("/questions/00000000-0000-0000-0000-000000000001/", "questions", "location"),
        ("/reviews/", "reviews", "page"),
        ("/taxonomy/", "taxonomy", "page"),
        ("/categories/", "categories", "page"),
        ("/configuracoes/", "settings", "page"),
        ("/dados/", "data", "page"),
        ("/prioridades/", "priority", "page"),
    ],
)
def test_current_location_needs_no_database(path: str, section: str, current: str) -> None:
    # No django_db mark: a new query in this presentation processor fails the test.
    request = RequestFactory().get(path)
    request.resolver_match = resolve(path)
    assert navigation(request) == {
        "workspace_navigation": True,
        "nav_current": {section: current},
    }


def test_shell_remains_available_without_workspace_in_answer_context() -> None:
    request = RequestFactory().get("/reviews/")
    request.resolver_match = resolve("/reviews/")
    html = render_to_string("reviews/complete.html", {}, request=request)
    assert 'aria-label="Navegação principal"' in html
    assert 'href="/reviews/" aria-current="page"' in html
    assert 'href="/dados/"' in html
    assert 'href="/questions/new/"' in html
    assert 'id="theme-toggle"' in html
    assert html.index("js/theme.js") < html.index("css/app.css")
    assert 'type="button" aria-label="Ativar tema claro" hidden' in html
    assert "/static/img/cei-favicon.svg" in html
    assert "/static/img/cei-icon.svg" in html
    assert "Caderno de Erros Inteligente" in html and "Mesa de Estudos" in html
    assert html.count('class="nav-icon" width="20" height="20" aria-hidden="true"') == 9
    references = re.findall(r"navigation\.svg#([a-z-]+)", html)
    sprite = (ROOT / "src/static/img/navigation.svg").read_text(encoding="utf-8")
    assert len(set(references)) == 9
    assert all(f'<symbol id="{name}"' in sprite for name in references)


def test_first_access_uses_dark_without_exposing_workspace_navigation() -> None:
    request = RequestFactory().get("/primeiro-acesso/")
    request.resolver_match = resolve("/primeiro-acesso/")
    html = render_to_string("accounts/initial_setup.html", {}, request=request)
    assert 'data-theme="dark"' in html
    assert 'aria-label="Navegação principal"' not in html
    assert 'id="theme-toggle"' in html
    assert "<noscript>" in html


def luminance(color: str) -> float:
    channels = [int(color[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    linear = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in channels]
    return sum(a * b for a, b in zip(linear, (0.2126, 0.7152, 0.0722), strict=True))


@pytest.mark.parametrize("theme", ["dark", "light"])
def test_both_palettes_cover_text_actions_feedback_and_focus(theme: str) -> None:
    css = (ROOT / "src/static/css/app.css").read_text(encoding="utf-8")
    selector = ":root" if theme == "dark" else ':root[data-theme="light"]'
    block = css.split(selector + " {", 1)[1].split("}", 1)[0]
    colors = dict(re.findall(r"--([a-z-]+):\s*(#[0-9a-fA-F]{6})", block))
    pairs = (
        [("text", surface) for surface in ("background", "surface", "surface-soft", "notice-bg")]
        + [("muted", surface) for surface in ("background", "surface", "surface-soft")]
        + [
            ("primary", "surface"),
            ("primary", "surface-soft"),
            ("primary-hover", "surface"),
            ("action-text", "primary"),
            ("action-text", "primary-hover"),
            ("danger-text", "danger-bg"),
            ("danger-text", "danger-hover"),
            ("error", "error-bg"),
            ("error", "surface"),
            ("success", "success-bg"),
            ("success", "surface"),
            ("review-due", "review-due-bg"),
            ("review-future", "review-future-bg"),
            ("error", "surface-soft"),
            ("review-due", "surface-soft"),
            ("review-future", "surface-soft"),
        ]
    )
    for foreground, background in pairs:
        lighter, darker = sorted(
            (luminance(colors[foreground]), luminance(colors[background])), reverse=True
        )
        assert (lighter + 0.05) / (darker + 0.05) >= 4.5, (theme, foreground, background)
    for surface in ("surface", "surface-soft", "background"):
        lighter, darker = sorted(
            (luminance(colors["focus"]), luminance(colors[surface])), reverse=True
        )
        assert (lighter + 0.05) / (darker + 0.05) >= 3, (theme, "focus", surface)


def test_theme_script_is_in_the_public_source_distribution() -> None:
    from scripts.source_release import payload

    assert payload()["src/static/js/theme.js"] == (ROOT / "src/static/js/theme.js").read_bytes()
    for name in (
        "src/static/img/cei-favicon.svg",
        "src/static/img/cei-icon.svg",
        "src/static/img/navigation.svg",
        "src/static/js/performance-charts.js",
        "src/templates/accounts/_accuracy_chart.html",
        "src/templates/accounts/_performance_charts.html",
    ):
        assert payload()[name] == (ROOT / name).read_bytes()
