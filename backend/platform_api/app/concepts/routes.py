import traceback
import logging

logger = logging.getLogger(__name__)

from fastapi import APIRouter, Depends, HTTPException
from ..auth.dependencies import get_current_user
from engines.tandil.knowledge.concept.models import Concept, ConceptItem
from engines.tandil.knowledge.concept.application import ConceptApplication
from db.repositories.concept_version_repository import ConceptVersionRepository


router = APIRouter(
    prefix="/concepts",
    tags=["Concepts"]
)

application = ConceptApplication()

@router.post("/submit")
async def submit_concept(payload: dict):
    try:
        from engines.tandil.knowledge.concept.models import Concept, ConceptItem

        concept = Concept()

        for key, value in payload.get("items", {}).items():
            if concept.has_valid_item_key(key):
                concept.set_item(
                    ConceptItem(
                        item_key=key,
                        value=value,
                    )
                )

        return application.submit_for_review(
            concept,
            user_id=str(payload.get("creator_user_code") or ""),
            creator_user_code=payload.get("creator_user_code"),
            source_mobile_id=payload.get("source_mobile_id"),
        )

    except Exception as e:
        logger.error("CONCEPT SUBMIT FAILED")
        logger.error(str(e))
        logger.error(traceback.format_exc())

        return {
            "error": str(e),
            "type": type(e).__name__,
        }


@router.get("/pending")
async def pending_concepts():
    try:
        repository = ConceptVersionRepository()

        items = repository.get_pending_approvals()

        return {
            "success": True,
            "count": len(items),
            "items": items,
        }

    except Exception as e:
        logger.error("GET PENDING CONCEPTS FAILED")
        logger.error(str(e))
        logger.error(traceback.format_exc())

        return {
            "success": False,
            "error": str(e),
            "type": type(e).__name__,
        }

@router.get("")
async def get_concepts():
    try:
        repository = ConceptVersionRepository()
        items = repository.get_all_concepts()

        return {
            "success": True,
            "count": len(items),
            "items": [dict(item) for item in items],
        }

    except Exception as e:
        logger.error("GET CONCEPTS FAILED")
        logger.error(str(e))
        logger.error(traceback.format_exc())

        return {
            "success": False,
            "error": str(e),
            "type": type(e).__name__,
        }

@router.post("/{concept_code}/completion-rounds/submit")
async def submit_completion_round(
    concept_code: str,
    payload: dict,
    current_user=Depends(get_current_user),
):
    try:
        repository = ConceptVersionRepository()

        version = str(payload.get("version") or "").strip()
        if not version:
            raise HTTPException(
                status_code=400,
                detail={"reason": "CONCEPT_VERSION_REQUIRED"},
            )

        concept = repository.load_concept(
            concept_code=concept_code,
            version=version,
        )
        if concept is None:
            raise HTTPException(
                status_code=404,
                detail={"reason": "CONCEPT_NOT_FOUND"},
            )

        if concept.system.status != "PUBLISHED":
            raise HTTPException(
                status_code=409,
                detail={"reason": "CONCEPT_NOT_PUBLISHED"},
            )

        creator = str(concept.system.creator or "").strip()
        if isinstance(current_user, dict):
            user_values = (
                current_user.get("user_code"),
                current_user.get("creator_user_code"),
                current_user.get("id"),
                current_user.get("user_id"),
            )
        else:
            user_values = (
                getattr(current_user, "user_code", None),
                getattr(current_user, "creator_user_code", None),
                getattr(current_user, "id", None),
                getattr(current_user, "user_id", None),
            )

        user_id = next(
            (str(value).strip() for value in user_values if value is not None and str(value).strip()),
            "",
        )

        if not creator or not user_id or user_id != creator:
            raise HTTPException(
                status_code=403,
                detail={"reason": "CONCEPT_OWNER_REQUIRED"},
            )

        result = application.submit_completion_round(
            concept,
            user_id=user_id,
            creator_user_code=creator,
            source_mobile_id=payload.get("source_mobile_id"),
            item_updates=payload.get("items"),
        )

        if not result.get("success"):
            raise HTTPException(status_code=409, detail=result)

        return result

    except HTTPException:
        raise
    except Exception as e:
        logger.error("CONCEPT COMPLETION ROUND SUBMIT FAILED")
        logger.error(str(e))
        logger.error(traceback.format_exc())
        raise HTTPException(
            status_code=500,
            detail={"reason": "COMPLETION_ROUND_SUBMIT_FAILED"},
        )


@router.get("/{concept_code}")
async def get_concept(concept_code: str, version: str = "1.0"):
    try:
        repository = ConceptVersionRepository()

        concept = repository.load_concept(
            concept_code=concept_code,
            version=version,
        )

        if concept is None:
            return {
                "success": False,
                "reason": "CONCEPT_NOT_FOUND",
            }

        return {
            "success": True,
            "concept": {
                "id": concept.system.database_id,
                "concept_code": concept.concept_code,
                "version": concept.system.version,
                "status": concept.system.status,
                "completeness": concept.system.completeness,
                "creator": concept.system.creator,
                "items": {
                    key: item.value
                    for key, item in concept.items.items()
                },
            },
        }

    except Exception as e:
        logger.error("GET CONCEPT FAILED")
        logger.error(str(e))
        logger.error(traceback.format_exc())

        return {
            "success": False,
            "error": str(e),
            "type": type(e).__name__,
        }


@router.post("/{queue_id}/reject")
async def reject_concept(
    queue_id: int,
    current_user=Depends(get_current_user),
):
    raise HTTPException(
        status_code=403,
        detail={
            "reason": "REVIEWER_AUTHORITY_DISABLED",
            "approval_id": queue_id,
        },
    )


@router.post("/{queue_id}/approve")
async def approve_concept(
    queue_id: int,
    current_user=Depends(get_current_user),
):
    raise HTTPException(
        status_code=403,
        detail={
            "reason": "REVIEWER_AUTHORITY_DISABLED",
            "approval_id": queue_id,
        },
    )
