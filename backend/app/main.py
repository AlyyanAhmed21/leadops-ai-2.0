
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.core.config import settings

from app.api.v1.leads import router as leads_router
from app.api.v1.integrations import router as integrations_router


app = FastAPI(title="LeadOps AI", version="2.1.0")

if settings.FRONTEND_ORIGIN:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[origin.strip() for origin in settings.FRONTEND_ORIGIN.split(",") if origin.strip()],
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "Idempotency-Key", "X-HubSpot-Signature"],
    )

app.include_router(leads_router, prefix="/api/v1")
app.include_router(integrations_router, prefix="/api/v1")


@app.get("/health")
def health_check():
    return {"status": "ok"}
