# app/main.py
import logging

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from prometheus_fastapi_instrumentator import Instrumentator

from src.api.v1 import router as api_v1_router
from src.configs.logs import setup_logging
from src.dependencies.auth import require_api_token

# Setup logging
setup_logging()
logger = logging.getLogger(__name__)

app = FastAPI(title="R2D2 API", version="0.0.4")
instrumentator = (
    Instrumentator(
        should_group_status_codes=False,
        excluded_handlers=["/health", "/metrics"],
    )
    .instrument(app)
    .expose(app, endpoint="/metrics", include_in_schema=False)
)

# Include CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Adjust this to your needs
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_v1_router)


@app.get("/", dependencies=[Depends(require_api_token)])
def read_root():
    return {"message": "Hello R2D2 services"}


@app.get("/health")
def health_check():
    return {"status": "ok"}
