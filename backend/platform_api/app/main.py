# Resolve the sibling Finance repository before importing Finance modules.
import sys
from pathlib import Path

FINANCE_REPO = (
    Path(__file__).resolve().parents[3].parent
    / "2FUN-FINANCE-BLOCKCHAIN"
)
if (FINANCE_REPO / "financial_core").is_dir():
    finance_path = str(FINANCE_REPO)
    if finance_path not in sys.path:
        sys.path.insert(0, finance_path)

from db.migrations import run_migrations
from db.migrations.create_concept_version_architecture import run as run_concept_migration
from db.migrations.create_concept_item_reviews import run as run_concept_item_reviews_migration
from db.migrations.create_reviewer_authority import run as run_reviewer_authority_migration
from app.concepts.routes import router as concepts_router
from app.governance.reviewer_routes import router as reviewer_authority_router
from app.events.routes import router as events_router
from fastapi import FastAPI
from app.auth.routes import router as auth_router
from app.diagnostic.routes import router as diagnostic_router
from app.channel.routes import router as channel_router
from app.settlement.routes import (
    router as daily_settlement_router,
    SETTLEMENT_ENABLED,
)

app = FastAPI(
    title="2FUN Platform API",
    version="0.1.0"
)

@app.on_event("startup")
async def startup():
    run_migrations(include_finance=False)
    run_concept_migration()
    run_concept_item_reviews_migration()
    run_reviewer_authority_migration()

app.include_router(auth_router)
app.include_router(events_router)
app.include_router(diagnostic_router)
app.include_router(concepts_router)
app.include_router(channel_router)
app.include_router(daily_settlement_router)
app.include_router(reviewer_authority_router)

@app.get("/")
async def root():
    return {
        "status": "ok",
        "service": "2FUN Platform API"
    }

@app.get("/health")
async def health():
    return {
        "status": "healthy",
        "settlement": "ENABLED" if SETTLEMENT_ENABLED else "DISABLED",
    }
