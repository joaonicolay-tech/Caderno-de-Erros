"""Integração da apresentação V0.4-S3 com a fachada analítica S2."""

import re
from datetime import date
from decimal import Decimal
from pathlib import Path
from unittest.mock import Mock, patch
from uuid import uuid4

import pytest
from django.test import Client
from django.urls import reverse

from modules.accounts.services import LOCAL_WORKSPACE_ID
from modules.analytics.read_models import (
    ActivitySummary,
    ErrorCategoryBreakdown,
    ErrorCategoryRow,
    PerformanceBreakdown,
    PerformanceRow,
    Ratio,
    ReviewSummary,
)
from shared.application.bootstrap import bootstrap_local_workspace


def _ratio(numerator: int, denominator: int) -> Ratio:
    return Ratio(
        numerator=numerator,
        denominator=denominator,
        percent=(Decimal(numerator) * 100 / Decimal(denominator)) if denominator else None,
    )


def _chart_sections(html: str) -> dict[str, tuple[bool, str]]:
    return {
        chart: (" hidden" in attributes, contents)
        for chart, attributes, contents in re.findall(
            r'<section data-performance-panel="([^"]+)"([^>]*)>(.*?)</section>', html, re.S
        )
    }


@pytest.mark.django_db
def test_dashboard_empty_state_distinguishes_unknown_accuracy_from_zero() -> None:
    bootstrap_local_workspace(timezone_id="America/Sao_Paulo")

    response = Client().get(reverse("accounts:home"))
    html = response.content.decode("utf-8")

    assert response.status_code == 200
    assert "Taxa de acerto" in html
    assert "Ainda sem tentativas válidas." in html
    assert "0.0%" not in html
    assert "Ainda não há erros válidos para classificar." in html
    charts = _chart_sections(html)
    assert "Ainda não há erros classificados" in charts["categorias"][1]
    assert "Responda e confirme" in charts["respostas"][1]
    assert 'class="chart-ring"' not in html


@pytest.mark.django_db
@pytest.mark.parametrize(("correct", "incorrect"), [(2, 2), (0, 4), (4, 0)])
def test_dashboard_renders_s2_values_and_residue_without_reinterpretation(
    correct: int, incorrect: int
) -> None:
    bootstrap_local_workspace(timezone_id="America/Sao_Paulo")
    analytics = Mock()
    analytics.activity.return_value = ActivitySummary(
        3, 2, 4, 2, 2, correct, incorrect, _ratio(correct, 4)
    )
    analytics.reviews.return_value = ReviewSummary(date(2026, 9, 10), 1, 2, 3, 4)
    math = PerformanceRow(uuid4(), "Matemática", None, 3, 2, 1, _ratio(2, 3))
    empty = PerformanceRow(uuid4(), "Sem amostra", None, 0, 0, 0, _ratio(0, 0))
    zero = PerformanceRow(uuid4(), "Zero acertos", None, 1, 0, 1, _ratio(0, 1))
    analytics.performance_pair.return_value = (
        PerformanceBreakdown((math, empty), 0, 3),
        PerformanceBreakdown((zero,), 3, 4),
    )
    analytics.error_categories.return_value = ErrorCategoryBreakdown(
        rows=(ErrorCategoryRow(uuid4(), "ATTENTION", "Atenção", 1, _ratio(1, 1)),),
        classified_errors=1,
        unclassified_errors=1,
        eligible_errors=2,
    )

    with patch("modules.accounts.views.AnalyticsService", return_value=analytics) as service:
        response = Client().get(reverse("accounts:home"), {"grafico": "categorias"})

    html = response.content.decode("utf-8")
    assert response.status_code == 200
    service.assert_called_once_with(workspace_id=LOCAL_WORKSPACE_ID)
    assert "Respostas iniciais: 2 · Revisões: 2" in html
    assert "Concluídas hoje" in html and "Devidas hoje" in html
    assert 'href="/reviews/?section=OVERDUE"' in html
    assert 'href="/reviews/?section=DUE"' in html
    assert 'href="/reviews/?section=FUTURE"' in html
    assert 'aria-label="2 revisões atrasadas"' in html
    assert 'href="/questions/?review_status=OVERDUE"' not in html
    assert "Matemática" in html and "66,7%" in html
    assert "Sem amostra" in html and "Sem dados" in html
    analytics.performance_pair.assert_called_once_with()
    charts = _chart_sections(html)
    assert [name for name, (hidden, _) in charts.items() if not hidden] == ["categorias"]
    assert 'value="66.666667"' in charts["disciplinas"][1]
    assert charts["disciplinas"][1].count("<meter") == 1  # Missing sample has no bar.
    assert "66,7%</strong> · 2 de 3" in charts["disciplinas"][1]
    assert "Sem dados" in charts["disciplinas"][1]
    assert 'value="0.000000"' in charts["assuntos"][1]
    assert "0,0%</strong> · 0 de 1" in charts["assuntos"][1]
    assert 'max="1" value="1"' in charts["categorias"][1]
    assert "100,0%</strong> · 1 de 1" in charts["categorias"][1]
    assert "Erros válidos sem classificação, fora do gráfico: 1." in charts["categorias"][1]
    discipline_data = charts["disciplinas"][1].split('<details class="chart-details">')[1]
    assert '<table aria-labelledby="chart-disciplinas-title">' in discipline_data
    assert (
        '<th scope="row">Matemática</th><td>3</td><td>2</td><td>1</td><td>66,7%</td>'
        in discipline_data
    )
    subject_data = charts["assuntos"][1].split('<details class="chart-details">')[1]
    assert '<table aria-labelledby="chart-assuntos-title">' in subject_data
    assert (
        '<th scope="row">Zero acertos</th><td>1</td><td>0</td><td>1</td><td>0,0%</td>'
        in subject_data
    )
    assert "3 tentativas válidas sem vínculo com assunto" in subject_data
    category_data = charts["categorias"][1].split('<details class="chart-details">')[1]
    assert '<table aria-labelledby="chart-categories-title">' in category_data
    assert '<th scope="row">Atenção</th><td>1</td><td>100,0% · 1 de 1</td>' in category_data
    assert "<dt>Erros válidos sem classificação</dt><dd>1</dd>" in category_data
    assert "<dt>Total de erros válidos</dt><dd>2</dd>" in category_data
    overall = charts["respostas"][1]
    assert f"<dd>{correct}</dd>" in overall and f"<dd>{incorrect}</dd>" in overall
    assert ('class="ring-correct"' in overall) is bool(correct)
    if correct:
        assert f'stroke-dasharray="{25 * correct}.000000 100"' in overall
    assert f"<strong>{25 * correct},0%</strong>" in overall
    assert f"<dt>Taxa de acerto</dt><dd>{25 * correct},0% · {correct} de 4</dd>" in overall


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("requested", "expected"),
    [
        (None, "disciplinas"),
        ("assuntos", "assuntos"),
        ("categorias", "categorias"),
        ("respostas", "respostas"),
        ("<x>", "disciplinas"),
    ],
)
def test_chart_selection_has_a_server_fallback(requested: str | None, expected: str) -> None:
    bootstrap_local_workspace(timezone_id="America/Sao_Paulo")
    html = Client().get("/", {"grafico": requested} if requested else {}).content.decode()
    assert html.index('id="activity-title"') < html.index('id="analysis-title"')
    assert f'<option value="{expected}" selected>' in html
    charts = _chart_sections(html)
    assert [name for name, (hidden, _) in charts.items() if not hidden] == [expected]
    for _, contents in charts.values():
        assert re.findall(r"<details\b[^>]*>", contents) == ['<details class="chart-details">']
        assert "<summary>Dados detalhados" in contents
    assert not re.search(r'aria-labelledby="(?:discipline|subject|error-category)-title"', html)
    assert 'method="get" action="/#analise-de-desempenho"' in html


def test_dashboard_view_delegates_analytics_to_s2() -> None:
    content = Path("src/modules/accounts/views.py").read_text(encoding="utf-8")

    assert "AnalyticsService(workspace_id=workspace.id)" in content
    assert "Question.objects" not in content
    assert "Attempt.objects" not in content
    assert "ReviewCycle.objects" not in content
