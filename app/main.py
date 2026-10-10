
from fastapi import FastAPI

from app.api.routes.problems import router as problems_router

app = FastAPI(
    title="HatchMatch API",
    description="Backend API for the HatchMatch platform",
    version="0.1.0",
)

app.include_router(problems_router)


@app.get("/api/v1/health")
def health_check():
    return {
        "status": "healthy",
        "service": "HatchMatch API",
    }
