"""FastAPI entrypoint for the VoxGuard AI safety verification prototype."""

import logging
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Query, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import PROTOTYPE_DISCLAIMER, Settings, get_settings
from app.db import (
    AuditRepository,
    DatabasePersistenceError,
    IdempotencyConflictError,
)
from app.engine.verifier import verify_conversation
from app.logging_utils import get_logger, log_audit_event
from app.policies.loader import apply_policy_overrides, load_policy_bundle
from app.schemas import (
    AuditListResponse,
    AuditMetricsResponse,
    AuditRecordResponse,
    AuditSubmitRequest,
    ErrorDetail,
    ErrorResponse,
    HealthResponse,
    OverallAuditOutcome,
    PolicyDefinition,
    PolicyListResponse,
)

logger = get_logger()


def get_repo(request: Request) -> AuditRepository:
    """Resolve the application-scoped audit repository."""
    return request.app.state.repository


def get_policies(request: Request) -> tuple[str, list[PolicyDefinition]]:
    """Resolve the application-scoped demonstration policy bundle."""
    return request.app.state.policy_version, request.app.state.base_policies


def _error_response(
    status_code: int,
    code: str,
    message: str,
    details: object | None = None,
) -> JSONResponse:
    body = ErrorResponse(error=ErrorDetail(code=code, message=message, details=details))
    return JSONResponse(status_code=status_code, content=body.model_dump(mode="json"))


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create and configure a FastAPI application instance."""
    resolved_settings = settings or get_settings()
    policy_version, base_policies = load_policy_bundle(resolved_settings.policies_path)
    repo = AuditRepository(resolved_settings.database_path)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.settings = resolved_settings
        app.state.repository = repo
        app.state.policy_version = policy_version
        app.state.base_policies = base_policies
        repo.init_schema()
        log_audit_event(
            logger,
            logging.INFO,
            event="backend_started",
            rule_count=len(base_policies),
        )
        yield

    app = FastAPI(
        title=resolved_settings.app_name,
        version=resolved_settings.app_version,
        description=(
            "Prototype deterministic voice transcript safety verification API. "
            "Not a certified regulatory compliance system."
        ),
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=resolved_settings.cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Content-Type", "Accept"],
    )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        _request: Request,
        exc: RequestValidationError,
    ) -> JSONResponse:
        # Sanitize validation errors so raw input values (which may hold PII) are not echoed
        sanitized_errors = [
            {
                "loc": list(err.get("loc", ())),
                "msg": err.get("msg", "Invalid input"),
                "type": err.get("type", "value_error"),
            }
            for err in exc.errors()
        ]
        log_audit_event(
            logger,
            logging.WARNING,
            event="validation_failed",
            status_code=422,
            error_code="VALIDATION_ERROR",
        )
        return _error_response(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            code="VALIDATION_ERROR",
            message="Request payload failed schema validation.",
            details=sanitized_errors,
        )

    @app.exception_handler(DatabasePersistenceError)
    async def database_exception_handler(
        _request: Request,
        _exc: DatabasePersistenceError,
    ) -> JSONResponse:
        log_audit_event(
            logger,
            logging.ERROR,
            event="database_error",
            status_code=503,
            error_code="DATABASE_UNAVAILABLE",
        )
        return _error_response(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            code="DATABASE_UNAVAILABLE",
            message="Audit storage is temporarily unavailable.",
        )

    @app.exception_handler(IdempotencyConflictError)
    async def idempotency_conflict_handler(
        _request: Request,
        exc: IdempotencyConflictError,
    ) -> JSONResponse:
        log_audit_event(
            logger,
            logging.WARNING,
            event="idempotency_conflict",
            status_code=409,
            error_code="CONVERSATION_ID_CONFLICT",
        )
        return _error_response(
            status.HTTP_409_CONFLICT,
            code="CONVERSATION_ID_CONFLICT",
            message=str(exc),
        )

    @app.exception_handler(HTTPException)
    async def http_exception_handler(
        _request: Request,
        exc: HTTPException,
    ) -> JSONResponse:
        code = "NOT_FOUND" if exc.status_code == 404 else "HTTP_ERROR"
        return _error_response(
            exc.status_code,
            code=code,
            message=str(exc.detail),
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(
        _request: Request,
        _exc: Exception,
    ) -> JSONResponse:
        log_audit_event(
            logger,
            logging.ERROR,
            event="unhandled_error",
            status_code=500,
            error_code="INTERNAL_SERVER_ERROR",
        )
        return _error_response(
            status.HTTP_500_INTERNAL_SERVER_ERROR,
            code="INTERNAL_SERVER_ERROR",
            message="An unexpected internal error occurred.",
        )

    @app.get("/health", response_model=HealthResponse, tags=["System"])
    async def health_check(
        repository: Annotated[AuditRepository, Depends(get_repo)],
        policy_bundle: Annotated[tuple[str, list[PolicyDefinition]], Depends(get_policies)],
    ) -> JSONResponse:
        version, policies = policy_bundle
        db_ok = repository.check_health()
        payload = HealthResponse(
            status="ok" if db_ok else "degraded",
            service=resolved_settings.app_name,
            version=resolved_settings.app_version,
            database_ok=db_ok,
            policies_loaded=len(policies),
            policy_version=version,
            compliance_disclaimer=PROTOTYPE_DISCLAIMER,
        )
        http_status = status.HTTP_200_OK if db_ok else status.HTTP_503_SERVICE_UNAVAILABLE
        return JSONResponse(status_code=http_status, content=payload.model_dump(mode="json"))

    @app.get("/api/v1/policies", response_model=PolicyListResponse, tags=["Policies"])
    async def list_policies(
        policy_bundle: Annotated[tuple[str, list[PolicyDefinition]], Depends(get_policies)],
    ) -> PolicyListResponse:
        version, policies = policy_bundle
        return PolicyListResponse(
            policy_version=version,
            policies=policies,
            compliance_disclaimer=PROTOTYPE_DISCLAIMER,
        )

    @app.post(
        "/api/v1/audits",
        response_model=AuditRecordResponse,
        status_code=status.HTTP_201_CREATED,
        responses={
            200: {"model": AuditRecordResponse, "description": "Idempotent replay of existing audit"},
            409: {"model": ErrorResponse, "description": "Conflicting payload for existing conversation_id"},
            422: {"model": ErrorResponse, "description": "Validation failure"},
            503: {"model": ErrorResponse, "description": "Database persistence failure"},
        },
        tags=["Audits"],
    )
    async def submit_audit(
        payload: AuditSubmitRequest,
        repository: Annotated[AuditRepository, Depends(get_repo)],
        policy_bundle: Annotated[tuple[str, list[PolicyDefinition]], Depends(get_policies)],
    ) -> JSONResponse:
        version, default_policies = policy_bundle
        effective_policies = apply_policy_overrides(default_policies, payload.policy_overrides)
        verification = verify_conversation(payload, effective_policies)

        record = repository.create_or_get_idempotent(payload, verification, version)
        http_status = status.HTTP_200_OK if record.idempotent_replay else status.HTTP_201_CREATED

        log_audit_event(
            logger,
            logging.INFO,
            event="audit_completed",
            audit_id=record.audit_id,
            conversation_id=record.conversation_id,
            outcome=record.overall_outcome,
            latency_ms=record.latency_ms,
            idempotent_replay=record.idempotent_replay,
        )
        return JSONResponse(status_code=http_status, content=record.model_dump(mode="json"))

    @app.get(
        "/api/v1/metrics",
        response_model=AuditMetricsResponse,
        responses={503: {"model": ErrorResponse}},
        tags=["Metrics"],
    )
    async def get_metrics(
        repository: Annotated[AuditRepository, Depends(get_repo)],
    ) -> AuditMetricsResponse:
        metrics = repository.get_metrics()
        log_audit_event(
            logger,
            logging.INFO,
            event="metrics_retrieved",
        )
        return metrics

    @app.get(
        "/api/v1/audits/{audit_id}",
        response_model=AuditRecordResponse,
        responses={
            404: {"model": ErrorResponse},
            503: {"model": ErrorResponse},
        },
        tags=["Audits"],
    )
    async def get_audit(
        audit_id: str,
        repository: Annotated[AuditRepository, Depends(get_repo)],
    ) -> AuditRecordResponse:
        record = repository.get_by_audit_id(audit_id)
        if record is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Audit record '{audit_id}' was not found.",
            )
        log_audit_event(
            logger,
            logging.INFO,
            event="audit_retrieved",
            audit_id=record.audit_id,
            conversation_id=record.conversation_id,
        )
        return record

    @app.get(
        "/api/v1/audits",
        response_model=AuditListResponse,
        responses={503: {"model": ErrorResponse}},
        tags=["Audits"],
    )
    async def list_audits(
        repository: Annotated[AuditRepository, Depends(get_repo)],
        limit: Annotated[int, Query(ge=1, le=100)] = 25,
        offset: Annotated[int, Query(ge=0)] = 0,
        outcome: Annotated[OverallAuditOutcome | None, Query()] = None,
        queue: Annotated[str | None, Query(min_length=1, max_length=64)] = None,
        conversation_id: Annotated[str | None, Query(min_length=1, max_length=128)] = None,
    ) -> AuditListResponse:
        items, total = repository.list_audits(
            limit=limit,
            offset=offset,
            outcome=outcome,
            queue=queue,
            conversation_id=conversation_id,
        )
        log_audit_event(
            logger,
            logging.INFO,
            event="audits_listed",
            limit=limit,
            offset=offset,
        )
        return AuditListResponse(
            items=items,
            total=total,
            limit=limit,
            offset=offset,
            compliance_disclaimer=PROTOTYPE_DISCLAIMER,
        )

    return app


app = create_app()
