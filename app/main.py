
from fastapi import FastAPI

app = FastAPI(
    title="HatchMatch API",
    description="Backend API for the HatchMatch platform",
    version="0.1.0",
)


@app.get("/api/v1/health")
def health_check():
    return {
        "status": "healthy",
        "service": "ProblemHub API",
    }
