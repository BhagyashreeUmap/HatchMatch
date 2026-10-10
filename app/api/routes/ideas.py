
from fastapi import APIRouter, HTTPException

from app.models.report import IdeaCheckRequest

router = APIRouter(
    prefix="/api/v1/ideas",
    tags=["Ideas"],
)


@router.post("/check")
def check_idea(request: IdeaCheckRequest):
    raise HTTPException(
        status_code=501,
        detail=(
            "Idea checking is not connected yet. "
            "AI structuring and search integration are pending."
        ),
    )
