from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from ..auth.dependencies import get_current_user
from engines.governance.reviewer_authority import ReviewerAuthority


router = APIRouter(
    prefix="/governance/reviewers",
    tags=["Reviewer Authority"],
)


class ReviewerDecisionRequest(BaseModel):
    appointment_id: int
    assignment_id: int
    specialty_domain: str
    concept_id: str
    concept_code: str
    concept_version: str
    item_key: str
    decision_type: str
    rejection_reason: str | None = None


def get_reviewer_authority():
    return ReviewerAuthority()


def get_authenticated_reviewer_id(current_user):
    user_id = getattr(current_user, "id", None)

    if user_id is None:
        raise HTTPException(
            status_code=401,
            detail="Authenticated user identity is unavailable",
        )

    return str(user_id)


@router.get("/me/authority")
def get_my_review_authority(
    specialty_domain: str = Query(..., min_length=1),
    current_user=Depends(get_current_user),
    authority: ReviewerAuthority = Depends(get_reviewer_authority),
):
    reviewer_id = get_authenticated_reviewer_id(current_user)

    return {
        "reviewer_id": reviewer_id,
        "specialty_domain": specialty_domain,
        "authorized": authority.can_review(
            reviewer_id,
            specialty_domain,
        ),
    }


@router.get("/me/decisions")
def get_my_review_decisions(
    limit: int = Query(100, ge=1, le=1000),
    current_user=Depends(get_current_user),
    authority: ReviewerAuthority = Depends(get_reviewer_authority),
):
    reviewer_id = get_authenticated_reviewer_id(current_user)

    return {
        "reviewer_id": reviewer_id,
        "decisions": authority.get_review_history(
            reviewer_id,
            limit=limit,
        ),
    }


@router.get("/me/metrics")
def get_my_authority_metrics(
    current_user=Depends(get_current_user),
    authority: ReviewerAuthority = Depends(get_reviewer_authority),
):
    reviewer_id = get_authenticated_reviewer_id(current_user)

    return {
        "reviewer_id": reviewer_id,
        "metrics": authority.get_authority_metrics(reviewer_id),
    }


@router.post("/decisions", status_code=201)
def record_reviewer_decision(
    payload: ReviewerDecisionRequest,
    current_user=Depends(get_current_user),
    authority: ReviewerAuthority = Depends(get_reviewer_authority),
):
    reviewer_id = get_authenticated_reviewer_id(current_user)

    try:
        decision_id = authority.record_decision(
            reviewer_id=reviewer_id,
            appointment_id=payload.appointment_id,
            assignment_id=payload.assignment_id,
            specialty_domain=payload.specialty_domain,
            concept_id=payload.concept_id,
            concept_code=payload.concept_code,
            concept_version=payload.concept_version,
            item_key=payload.item_key,
            decision_type=payload.decision_type,
            decision_result=payload.decision_type,
            rejection_reason=payload.rejection_reason,
        )
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return {
        "success": True,
        "decision_id": decision_id,
        "reviewer_id": reviewer_id,
        "decision_type": payload.decision_type,
    }
