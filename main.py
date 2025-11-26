from fastapi import FastAPI
from catalog.api.routes import config_router, catalog_router
import uvicorn
import os

app = FastAPI(
    title="Python Iceberg REST Catalog",
    description="A Python-based Apache Iceberg REST Catalog implementation.",
    version="0.1.0",
)

# Mount config router (global)
app.include_router(config_router)

# Mount config router with prefix support so clients can call /v1/{prefix}/config
app.include_router(config_router, prefix="/v1/{prefix}")

# Mount catalog router with prefix support
# 1. Support /v1/{prefix}/...
app.include_router(catalog_router, prefix="/v1/{prefix}")

# 2. Support /v1/... (no prefix)
app.include_router(catalog_router, prefix="/v1")

@app.get("/health")
async def health_check():
    return {"status": "ok"}
