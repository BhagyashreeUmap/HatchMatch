
from fastapi import APIRouter, HTTPException

from app.models.report import IdeaReport
from app.services.firestore import db

router = APIRouter(
    prefix="/api/v1/reports",
    tags=["Reports"],
)

reports_collection = db.collection("reports")


@router.get("/{report_id}", response_model=IdeaReport)
def get_report(report_id: str):
    snapshot = reports_collection.document(report_id).get()

    if not snapshot.exists:
        raise HTTPException(
            status_code=404,
            detail="Report not found",
        )

    return snapshot.to_dict()
