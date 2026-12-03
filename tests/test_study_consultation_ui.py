"""Lot 2: visible pagination, discoverable filters and study presentation."""

from datetime import UTC, datetime, timedelta
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest
from django import forms
from django.template.loader import render_to_string
from django.test import Client, RequestFactory
from django.urls import resolve, reverse
from django.utils.html import escape

from modules.questions.services import create_active
from modules.reviews.selectors import list_review_queue
from modules.taxonomy.services import create_discipline, create_subject
from shared.application.bootstrap import bootstrap_local_workspace
from shared.domain.time import FixedClock, Instant


class Elements(HTMLParser):
    def __init__(self, html: str) -> None:
        super().__init__()
        self.elements: list[tuple[str, dict[str, str | None]]] = []
        self.feed(html)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.elements.append((tag, dict(attrs)))

    def details(self, identifier: str) -> dict[str, str | None]:
        return next(a for tag, a in self.elements if tag == "details" and a.get("id") == identifier)


@pytest.mark.django_db
def test_dashboard_puts_review_action_before_unchanged_activity() -> None:
    bootstrap_local_workspace(timezone_id="America/Sao_Paulo")
    html = Client().get("/").content.decode()
    assert html.index('id="reviews-title"') < html.index('id="activity-title"')
    for text in (
        "Questões cadastradas",
        "Questões respondidas",
        "Tentativas",
        "Acertos",
        "Erros",
        "Taxa de acerto",
        "Concluídas hoje",
        "Atrasadas",
        "Devidas hoje",
        "Futuras",
        "Sem dados",
        "Ainda sem tentativas válidas.",
    ):
        assert text in html
    assert "Não há revisões pendentes para responder agora." in html


@pytest.mark.django_db
def test_additional_filters_open_for_active_or_invalid_criteria_and_keep_controls() -> None:
    bootstrap_local_workspace(timezone_id="America/Sao_Paulo")
    client = Client()
    default = client.get("/questions/")
    parsed = Elements(default.content.decode())
    assert "open" not in parsed.details("additional-filters")
    controls = {attrs.get("name") for tag, attrs in parsed.elements if tag in {"input", "select"}}
    assert {
        "query",
        "status",
        "discipline",
        "subject",
        "subsubject",
        "review_status",
        "initial_result",
        "error_category",
    } <= controls
    for criteria in ({"review_status": "FUTURE"}, {"subject": "invalid-uuid"}):
        response = client.get("/questions/", criteria)
        assert "open" in Elements(response.content.decode()).details("additional-filters")
    invalid = client.get("/questions/", {"subject": "invalid-uuid"})
    assert invalid.context["form"].errors["subject"]


def test_native_menu_starts_collapsed_and_does_not_require_script_to_expand() -> None:
    request = RequestFactory().get("/reviews/")
    request.resolver_match = resolve("/reviews/")
    html = render_to_string("reviews/complete.html", {}, request=request)
    parsed = Elements(html)
    assert "open" not in parsed.details("workspace-menu")
    assert any(
        tag == "summary" and a.get("class") == "navigation-toggle" for tag, a in parsed.elements
    )
    assert 'href="/questions/"' in html and 'href="/reviews/"' in html
    assert "js/navigation.js" in html


@pytest.mark.parametrize("template", ["attempts/initial.html", "reviews/complete.html"])
def test_answer_keeps_full_escaped_text_and_does_not_reveal_feedback(template: str) -> None:
    class Answer(forms.Form):
        alternative_id = forms.ChoiceField(
            choices=[("a", "Alternativa A"), ("b", "Alternativa B")], widget=forms.RadioSelect
        )

    stem = "Enunciado completo " + "texto longo " * 150 + "<script>sentinela</script>"
    html = render_to_string(template, {"stem": stem, "answer": Answer()})
    assert str(escape(stem)) in html
    assert "Gabarito:" not in html
    assert "evaluated-option" not in html
    assert "data-eliminate-alternatives" in html
    assert "js/answer-options.js" in html
    assert 'name="action" value="answer"' in html
    assert 'value="confirm"' not in html
    assert 'value="cancel"' not in html


@pytest.mark.django_db
def test_all_queue_sections_over_twenty_have_independent_visible_page_controls(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    workspace = bootstrap_local_workspace(timezone_id="America/Sao_Paulo").workspace
    discipline = create_discipline(workspace_id=workspace.id, name="Paginação sintética")
    subject = create_subject(workspace_id=workspace.id, discipline_id=discipline.id, name="F1")
    now = datetime(2026, 11, 15, 15, tzinfo=UTC)
    for group, offset in enumerate((-3, -1, 0)):
        for index in range(21):
            create_active(
                workspace_id=workspace.id,
                discipline_id=discipline.id,
                subject_id=subject.id,
                stem=f"Grupo {group}, item {index}",
                alternatives=["A", "B"],
                correct_alternative_position=2,
                clock=FixedClock(Instant(now + timedelta(days=offset))),
            )
    actual = list_review_queue
    clock = FixedClock(Instant(now))
    monkeypatch.setattr(
        "modules.reviews.views.list_review_queue", lambda **kwargs: actual(clock=clock, **kwargs)
    )
    client = Client()
    first = client.get("/reviews/")
    all_first = first.context["queue_groups"]
    assert [g["section"].total for g in all_first] == [21, 21, 21]
    for i, group in enumerate(all_first):
        assert group["section"].page == 1 and group["section"].page_count == 2
        assert len(group["section"].entries) == 20
        assert not group["previous_url"] and group["next_url"]
        assert group["next_url"].replace("&", "&amp;") in first.content.decode()
        second = client.get("/reviews/" + group["next_url"])
        groups = second.context["queue_groups"]
        assert len(groups[i]["section"].entries) == 1
        assert groups[i]["section"].page == 2
        assert not groups[i]["next_url"]
        first_ids = {r.id for r in group["section"].entries}
        last_ids = {r.id for r in groups[i]["section"].entries}
        assert first_ids.isdisjoint(last_ids) and len(first_ids | last_ids) == 21
        assert all(g["section"].page == 1 for j, g in enumerate(groups) if i != j)
        restored = client.get("/reviews/" + groups[i]["previous_url"])
        assert [r.id for r in restored.context["queue_groups"][i]["section"].entries] == [
            r.id for r in group["section"].entries
        ]

    mixed = client.get("/reviews/?overdue_page=2&due_page=2&future_page=2")
    for group in mixed.context["queue_groups"]:
        query = parse_qs(urlsplit(group["previous_url"]).query)
        key = {"overdue": "overdue_page", "due": "due_page", "future": "future_page"}[
            group["anchor"]
        ]
        assert query[key] == ["1"]
        assert all(
            query[other] == ["2"]
            for other in ("overdue_page", "due_page", "future_page")
            if other != key
        )

    selected = client.get("/reviews/?section=FUTURE&due_page=2")
    assert 'href="?section=FUTURE" aria-current="page"' in selected.content.decode()
    assert 'class="review-state review-tone-future"' in selected.content.decode()
    assert len(selected.context["queue_groups"]) == 1
    group = selected.context["queue_groups"][0]
    query = parse_qs(urlsplit(group["next_url"]).query)
    assert query["section"] == ["FUTURE"] and query["due_page"] == ["2"]
    for review in group["section"].entries:
        assert (
            f'href="{reverse("reviews:complete", args=[review.id])}"'
            not in selected.content.decode()
        )
    for invalid, expected in (("999", 2), ("bad", 1), ("-1", 1)):
        adjusted = client.get("/reviews/", {"overdue_page": invalid})
        assert adjusted.context["queue_groups"][0]["section"].page == expected


def test_new_navigation_and_pagination_are_in_the_public_distribution() -> None:
    from scripts.source_release import payload

    files = payload()
    assert "src/static/js/navigation.js" in files
    assert "src/static/js/answer-options.js" in files
    assert "src/templates/attempts/_answer_form.html" in files
    assert "src/templates/attempts/_evaluation.html" in files
    assert "src/templates/reviews/_pagination.html" in files
    assert (
        files["src/static/js/theme.js"]
        == (Path(__file__).resolve().parents[1] / "src/static/js/theme.js").read_bytes()
    )
