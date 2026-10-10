
from uuid import uuid4

from fastapi import APIRouter, HTTPException

from datetime import datetime, timezone

from app.models.problem import (
    ProblemRequest,
    ProblemResponse,
    ProblemCard,
)
from app.services.firestore import db

router = APIRouter(
    prefix="/api/v1/problems",
    tags=["Problems"],
)

problems_collection = db.collection("problems")



@router.post("", response_model=ProblemResponse)
def create_problem(request: ProblemRequest):
    problem_id = str(uuid4())
    created_at = datetime.now(timezone.utc).isoformat()

    card = ProblemCard(
        title="Example problem",
        who="People experiencing this issue",
        pain=request.raw_text,
        frequency="Not yet assessed",
        workaround="Not yet assessed",
        category="Uncategorized",
    )

    response = ProblemResponse(
        id=problem_id,
        card=card,
        existing_solutions=[],
        shared=False,
        created_at=created_at,
    )

    try:
        problems_collection.document(problem_id).set(
            response.model_dump()
        )
    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Unable to save problem right now",
        )

    return response



@router.post("/{problem_id}/share")
def share_problem(problem_id: str):
    document = problems_collection.document(problem_id)
    snapshot = document.get()

    if not snapshot.exists:
        raise HTTPException(
            status_code=404,
            detail="Problem not found",
        )

    document.update({"shared": True})

    return {
        "id": problem_id,
        "shared": True,
        "message": "Problem shared successfully",
    }


@router.get("")
def list_shared_problems():
    snapshots = (
        problems_collection
        .where("shared", "==", True)
        .stream()
    )

    problems = [snapshot.to_dict() for snapshot in snapshots]

    return {"problems": problems}
