"""Adaptador HTTP local da jornada inicial protegida."""

import secrets
import uuid

from django.conf import settings
from django.core.exceptions import ValidationError
from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from modules.accounts.exceptions import WorkspaceAccessDenied
from modules.accounts.models import Workspace
from modules.accounts.services import (
    LOCAL_USER_ID,
    LOCAL_WORKSPACE_ID,
    get_workspace_for_owner,
)
from modules.errors.models import ErrorCategory

from .context import InitialAttemptError
from .correction_forms import AttemptReplacementForm, AttemptVoidForm
from .corrections import (
    AttemptCorrectionConflictError,
    AttemptCorrectionImpact,
    AttemptCorrectionService,
)
from .forms import AnswerForm, CancelForm, ConfirmationForm
from .models import Attempt, AttemptStatus, AttemptType
from .selectors import AttemptChainError, resolve_attempt_chain
from .services import AttemptService

SESSION_COOKIE = "initial_session"
COOKIE_SALT = "initial-session-v1"


def _workspace() -> Workspace | None:
    try:
        return get_workspace_for_owner(
            actor_user_id=LOCAL_USER_ID,
            workspace_id=LOCAL_WORKSPACE_ID,
        )
    except WorkspaceAccessDenied:
        return None


def _correction_preview(
    *, workspace: Workspace, attempt_id: uuid.UUID
) -> tuple[AttemptCorrectionImpact, Attempt]:
    service = AttemptCorrectionService(workspace_id=workspace.id)
    try:
        impact = service.preview(attempt_id=attempt_id)
        chain = resolve_attempt_chain(workspace_id=workspace.id, attempt_id=attempt_id)
    except (AttemptCorrectionConflictError, AttemptChainError) as error:
        raise Http404(
            "Esta tentativa não está disponível para correção neste espaço de estudo."
        ) from error
    tip = chain.tip
    if tip is None or tip.id != impact.effective_tip_id:
        raise Http404("A tentativa atual não está disponível.")
    return impact, tip


@never_cache
@require_http_methods(["GET"])
def correction_preview(request: HttpRequest, attempt_id: uuid.UUID) -> HttpResponse:
    workspace = _workspace()
    if workspace is None:
        return redirect("accounts:initial-setup")
    impact, tip = _correction_preview(workspace=workspace, attempt_id=attempt_id)
    return render(
        request,
        "attempts/correction_preview.html",
        {
            "workspace": workspace,
            "impact": impact,
            "attempt": tip,
            "breadcrumbs": [
                ("Início", reverse("accounts:home")),
                ("Linha do tempo", reverse("reviews:timeline", args=[tip.question_id])),
                ("Corrigir tentativa", ""),
            ],
        },
    )


@never_cache
@require_http_methods(["GET", "POST"])
def void_attempt(request: HttpRequest, attempt_id: uuid.UUID) -> HttpResponse:
    workspace = _workspace()
    if workspace is None:
        return redirect("accounts:initial-setup")
    impact, attempt = _correction_preview(workspace=workspace, attempt_id=attempt_id)
    form = AttemptVoidForm(
        request.POST if request.method == "POST" else None,
        initial={
            "expected_tip_id": impact.effective_tip_id,
            "correlation_id": uuid.uuid4(),
        },
    )
    stale_conflict = False
    if request.method == "POST" and form.is_valid():
        try:
            AttemptCorrectionService(workspace_id=workspace.id).void(
                attempt_id=attempt_id,
                expected_tip_id=form.cleaned_data["expected_tip_id"],
                reason_code=form.cleaned_data["reason_code"],
                correlation_id=form.cleaned_data["correlation_id"],
            )
            return redirect(
                f"{reverse('reviews:timeline', args=[attempt.question_id])}?result=attempt-voided"
            )
        except AttemptCorrectionConflictError as error:
            stale_conflict = True
            form.add_error(None, str(error))
        except (ValidationError, ValueError) as error:
            form.add_error(None, str(error))
    return render(
        request,
        "attempts/correction_void.html",
        {
            "workspace": workspace,
            "impact": impact,
            "attempt": attempt,
            "form": form,
            "stale_conflict": stale_conflict,
            "breadcrumbs": [
                ("Início", reverse("accounts:home")),
                ("Linha do tempo", reverse("reviews:timeline", args=[attempt.question_id])),
                ("Anular tentativa", ""),
            ],
        },
        status=409 if stale_conflict else 400 if request.method == "POST" and form.errors else 200,
    )


@never_cache
@require_http_methods(["GET", "POST"])
def replace_attempt(request: HttpRequest, attempt_id: uuid.UUID) -> HttpResponse:
    workspace = _workspace()
    if workspace is None:
        return redirect("accounts:initial-setup")
    impact, attempt = _correction_preview(workspace=workspace, attempt_id=attempt_id)
    form = AttemptReplacementForm(
        request.POST if request.method == "POST" else None,
        initial={
            "expected_tip_id": impact.effective_tip_id,
            "correlation_id": uuid.uuid4(),
            "idempotency_key": uuid.uuid4(),
        },
        workspace_id=workspace.id,
        revision_id=attempt.question_revision_id,
    )
    stale_conflict = False
    if request.method == "POST" and form.is_valid():
        try:
            AttemptCorrectionService(workspace_id=workspace.id).replace(
                attempt_id=attempt_id,
                expected_tip_id=form.cleaned_data["expected_tip_id"],
                selected_alternative_id=form.cleaned_data["selected_alternative"].id,
                reason_code=form.cleaned_data["reason_code"],
                perceived_ease=form.cleaned_data["perceived_ease"] or None,
                idempotency_key=form.cleaned_data["idempotency_key"],
                correlation_id=form.cleaned_data["correlation_id"],
            )
            return redirect(
                f"{reverse('reviews:timeline', args=[attempt.question_id])}?result=attempt-replaced"
            )
        except AttemptCorrectionConflictError as error:
            stale_conflict = True
            form.add_error(None, str(error))
        except (ValidationError, ValueError) as error:
            form.add_error(None, str(error))
    return render(
        request,
        "attempts/correction_replace.html",
        {
            "workspace": workspace,
            "impact": impact,
            "attempt": attempt,
            "form": form,
            "stale_conflict": stale_conflict,
            "breadcrumbs": [
                ("Início", reverse("accounts:home")),
                ("Linha do tempo", reverse("reviews:timeline", args=[attempt.question_id])),
                ("Substituir tentativa", ""),
            ],
        },
        status=409 if stale_conflict else 400 if request.method == "POST" and form.errors else 200,
    )


@never_cache
@require_http_methods(["GET", "POST"])
def initial(request: HttpRequest, question_id: uuid.UUID) -> HttpResponse:
    """Cookie contém só identificador aleatório assinado; dados ficam no servidor."""
    session = request.get_signed_cookie(SESSION_COOKIE, default="", salt=COOKIE_SALT)
    if not session and request.method == "POST":
        return HttpResponse("Sessão inválida. Reabra a questão.", status=403)
    session = session or secrets.token_urlsafe(32)
    service = AttemptService(
        actor_id=LOCAL_USER_ID, workspace_id=LOCAL_WORKSPACE_ID, session=session
    )
    cookie_name = f"initial_context_{question_id.hex}"
    token = request.get_signed_cookie(cookie_name, default="", salt=COOKIE_SALT) or ""
    try:
        response = _journey(request, question_id, service, token, cookie_name)
    except InitialAttemptError as error:
        already_answered = _has_valid_initial_attempt(question_id, service)
        status = 503 if error.code == "PERSISTENCE_FAILURE" else 409
        if error.code == "ACCESS_DENIED":
            status = 403
        if already_answered:
            response = render(
                request,
                "attempts/initial.html",
                {"already_answered": True, "question_id": question_id},
                status=409,
            )
        else:
            response = render(
                request,
                "attempts/initial.html",
                {
                    "error": (
                        "Não foi possível salvar. Envie novamente a mesma confirmação."
                        if status == 503
                        else "Não foi possível continuar esta resposta. Reabra a questão e tente novamente."
                    ),
                    "question_id": question_id,
                },
                status=status,
            )
        if status == 409 and error.code != "INVALID_DIAGNOSIS":
            response.delete_cookie(cookie_name)
    response.set_signed_cookie(
        SESSION_COOKIE,
        session,
        salt=COOKIE_SALT,
        httponly=True,
        samesite="Strict",
        secure=request.is_secure(),
    )
    response["Referrer-Policy"] = settings.FORM_POST_REFERRER_POLICY
    return response


def _has_valid_initial_attempt(question_id: uuid.UUID, service: AttemptService) -> bool:
    """Distingue a regra de uma tentativa única de contexto realmente inválido."""
    return Attempt.objects.filter(
        workspace_id=service.workspace_id,
        question_id=question_id,
        attempt_type=AttemptType.INITIAL,
        status=AttemptStatus.VALID,
    ).exists()


def _journey(
    request: HttpRequest,
    question_id: uuid.UUID,
    service: AttemptService,
    token: str,
    cookie_name: str,
) -> HttpResponse:
    action = request.POST.get("action", "") if request.method == "POST" else ""
    if action in {"confirm", "cancel"}:
        form = ConfirmationForm(request.POST) if action == "confirm" else CancelForm(request.POST)
        if isinstance(form, ConfirmationForm):
            form.fields["category_id"].queryset = ErrorCategory.objects.filter(  # type: ignore[attr-defined]
                workspace_id=service.workspace().id
            )
        if not form.is_valid() or form.cleaned_data["token"] != token:
            raise InitialAttemptError("INVALID_INPUT")
        context = service.context(token, allow_completed=action == "confirm")
        if context.question_id != question_id:
            raise InitialAttemptError("INVALID_CONTEXT")
        if action == "cancel":
            service.cancel(token)
            response = redirect("attempts:initial", question_id=question_id)
            response.delete_cookie(cookie_name)
            return response
        category = form.cleaned_data["category_id"]
        try:
            receipt = service.confirm(
                token=token,
                key=form.cleaned_data["key"],
                category_id=category.id if category else None,
                other_description=form.cleaned_data["other_description"],
            )
        except InitialAttemptError as error:
            if error.code not in {"INVALID_DIAGNOSIS", "PERSISTENCE_FAILURE"}:
                raise
            form.add_error(
                None,
                (
                    "Selecione uma categoria. Outra exige uma descrição."
                    if error.code == "INVALID_DIAGNOSIS"
                    else "Não foi possível salvar. Tente confirmar de novo com os mesmos dados."
                ),
            )
            return render(
                request,
                "attempts/initial.html",
                {
                    **service.feedback(token),
                    "confirmation": form,
                    "cancel": CancelForm(initial={"token": token}),
                },
                status=400 if error.code == "INVALID_DIAGNOSIS" else 503,
            )
        return render(
            request,
            "attempts/initial.html",
            {"receipt": receipt.id, "correct_attempt_confirmed": context.is_correct},
        )
    if request.method == "POST" and action != "answer":
        raise InitialAttemptError("INVALID_INPUT")
    if action == "answer" or not token:
        data = service.presentation(question_id)
        answer = AnswerForm(request.POST if action else None, initial=data)
        answer.fields["alternative_id"].choices = data["alternatives"]  # type: ignore[attr-defined]
        if action and answer.is_valid():
            if token:
                service.cancel(token)
            values = answer.cleaned_data
            token = service.evaluate(
                question_id=question_id,
                revision_id=values["revision_id"],
                lock_version=values["lock_version"],
                alternative_id=uuid.UUID(values["alternative_id"]),
            )
            response = redirect("attempts:initial", question_id=question_id)
            response.set_signed_cookie(
                cookie_name,
                token,
                salt=COOKIE_SALT,
                httponly=True,
                samesite="Strict",
                secure=request.is_secure(),
            )
            return response
        return render(
            request,
            "attempts/initial.html",
            {"stem": data["stem"], "answer": answer},
            status=400 if action else 200,
        )
    context = service.context(token)
    if context.question_id != question_id:
        raise InitialAttemptError("INVALID_CONTEXT")
    feedback = service.feedback(token)
    confirmation = ConfirmationForm(
        initial={"token": token, "key": uuid.uuid5(uuid.NAMESPACE_OID, context.nonce)}
    )
    confirmation.fields["category_id"].queryset = ErrorCategory.objects.filter(  # type: ignore[attr-defined]
        workspace_id=service.workspace_id
    )
    if context.is_correct:
        del confirmation.fields["category_id"]
        del confirmation.fields["other_description"]
    return render(
        request,
        "attempts/initial.html",
        {
            **feedback,
            "confirmation": confirmation,
            "cancel": CancelForm(initial={"token": token}),
        },
    )
