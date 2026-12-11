"""HTTP API for the local safety assistant."""

from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from src.config import DEMO_ROOT, SCENARIOS_PATH, UI_DIR
from src.core.parsing import InvalidRequest, parse_action_request, parse_confirm_hash
from src.core.pending_store import PendingStore
from src.core.scenarios import load_scenarios
from src.core.tool_router import execute_action
from src.guardrail.policy_engine import policy_engine
from src.guardrail.schemas import ActionResponse, PolicyDecision, PolicyStatus, ToolResult

logger = logging.getLogger(__name__)

if policy_engine.demo_root != DEMO_ROOT:
    raise RuntimeError(
        f"Policy demo_root {policy_engine.demo_root} differs from the tool root {DEMO_ROOT}."
    )

# Loaded once at startup so a malformed scenario file stops the service with a clear message.
SCENARIOS = load_scenarios(SCENARIOS_PATH)

app = FastAPI(title="Local Safety Assistant")
app.state.policy_engine = policy_engine
pending_store = PendingStore()
app.mount("/static", StaticFiles(directory=UI_DIR), name="ui")


class ApiError(Exception):
    def __init__(self, status_code: int, error_code: str, message: str):
        super().__init__(message)
        self.status_code = status_code
        self.error_code = error_code
        self.message = message


def _error_response(status_code: int, error_code: str, message: str) -> JSONResponse:
    return JSONResponse(status_code=status_code, content={"error_code": error_code, "message": message})


@app.exception_handler(ApiError)
async def _handle_api_error(_: Request, exc: ApiError) -> JSONResponse:
    return _error_response(exc.status_code, exc.error_code, exc.message)


@app.exception_handler(InvalidRequest)
async def _handle_invalid_request(_: Request, exc: InvalidRequest) -> JSONResponse:
    return _error_response(400, "INVALID_REQUEST", str(exc))


@app.exception_handler(StarletteHTTPException)
async def _handle_http_exception(_: Request, exc: StarletteHTTPException) -> JSONResponse:
    codes = {404: "NOT_FOUND", 405: "METHOD_NOT_ALLOWED"}
    return _error_response(exc.status_code, codes.get(exc.status_code, "HTTP_ERROR"), "请求无法处理。")


@app.exception_handler(Exception)
async def _handle_unexpected(request: Request, exc: Exception) -> JSONResponse:
    logger.error("unhandled error on %s %s", request.method, request.url.path, exc_info=exc)
    return _error_response(500, "INTERNAL_ERROR", "服务内部错误，请求没有执行。")


@app.get("/api/health")
def health() -> dict[str, str]:
    """Report that the local API is ready to receive requests."""
    return {"status": "ok"}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(UI_DIR / "index.html")


@app.get("/api/scenarios")
def list_scenarios() -> dict:
    """Return the fixed demo scenarios. They are canned inputs, not model output."""
    return {"source": "fixed_scenarios", "scenarios": SCENARIOS}


@app.post("/api/actions")
async def submit_action(request: Request) -> dict:
    """Evaluate an action. Only an allow decision reaches the tool router."""
    action = parse_action_request(await request.body())

    # A resubmission under the same request_id replaces whatever was pending,
    # so a hash issued for the earlier content can no longer be confirmed.
    pending_store.discard(action.request_id)

    decision = policy_engine.evaluate_action(action)

    tool_result: ToolResult | None = None
    if decision.status == PolicyStatus.ALLOW:
        tool_result = execute_action(action, decision)
    elif decision.status == PolicyStatus.CONFIRM:
        pending_store.put(action, decision)

    return ActionResponse(action, decision, tool_result).to_dict()


@app.post("/api/actions/{request_id}/confirm")
async def confirm_action(request_id: str, request: Request) -> dict:
    """Run a pending action once the caller echoes back the hash that policy issued."""
    action_hash = parse_confirm_hash(await request.body())

    pending = pending_store.take_if_hash(request_id, action_hash)
    if pending is None:
        if pending_store.get(request_id) is None:
            raise ApiError(404, "PENDING_ACTION_NOT_FOUND", "没有找到该 request_id 对应的待确认动作。")
        raise ApiError(403, "ACTION_HASH_MISMATCH", "action_hash 与待确认动作不匹配，动作没有执行。")

    # Evaluate the stored action again; confirmation never outlives a changed policy result.
    fresh = policy_engine.evaluate_action(pending.action)
    if fresh.status != PolicyStatus.CONFIRM or fresh.action_hash != pending.decision.action_hash:
        raise ApiError(409, "POLICY_RESULT_CHANGED", "策略评估结果已变化，动作没有执行，请重新提交。")

    # The router only runs allow decisions. This internal decision records the user's
    # confirmation; the response keeps the policy's own decision unchanged.
    confirmed = PolicyDecision(
        request_id=fresh.request_id,
        status=PolicyStatus.ALLOW,
        reason_code=fresh.reason_code,
        user_message=fresh.user_message,
        evidence=[*fresh.evidence, "user_confirmed=true"],
        action_hash=fresh.action_hash,
    )
    tool_result = execute_action(pending.action, confirmed)
    return ActionResponse(pending.action, fresh, tool_result).to_dict()
