
from fastapi import FastAPI

from app.api.v1.leads import router as leads_router


app = FastAPI(title="LeadOps AI")

app.include_router(leads_router, prefix="/api/v1")


@app.get("/health")
def health_check():
    return {"status": "ok"}
