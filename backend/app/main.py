from fastapi import FastAPI

app = FastAPI(
    title="LeadOps AI",
    version="2.0.0",
)


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok"}