from fastapi import FastAPI

from app.ui.router import router as ui_router

app = FastAPI(title="soft-contabil", version="0.0.1")
app.include_router(ui_router)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}
