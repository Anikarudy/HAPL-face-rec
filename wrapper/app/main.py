from __future__ import annotations

import logging
from typing import Any, Literal, Optional

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.compreface_client import CompreFaceClient, CompreFaceError
from app.settings import settings
from app.storage import EnrollmentStore


app = FastAPI(title="Doctor Face Verification Wrapper", version="0.1.0")

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("face-wrapper")

store = EnrollmentStore(settings.database_url)
client = CompreFaceClient(base_url=settings.compreface_url, api_key=settings.compreface_api_key)

# Minimal static UI (webcam capture)
app.mount("/static", StaticFiles(directory="/app/static"), name="static")


def _tier(similarity: float) -> tuple[Literal["match", "warning", "no_match"], Literal["high", "medium", "low"]]:
    if similarity >= settings.match_threshold:
        return "match", "high"
    if similarity >= settings.warning_threshold:
        return "warning", "medium"
    return "no_match", "low"


def _thresholds() -> dict[str, float]:
    return {"match": float(settings.match_threshold), "warning": float(settings.warning_threshold)}


def _require_thresholds_valid() -> None:
    if not (0.0 <= settings.warning_threshold <= settings.match_threshold <= 1.0):
        raise HTTPException(status_code=500, detail={"status": "error", "reason": "invalid_threshold_config"})


def _strip_data_url_prefix(value: str) -> str:
    # Accept both raw base64 and data URLs like: data:image/jpeg;base64,....
    if value.startswith("data:") and ";base64," in value:
        return value.split(";base64,", 1)[1]
    return value


async def _parse_doctor_and_image(request: Request) -> tuple[str, Literal["multipart", "json"], dict[str, Any]]:
    """Parse doctor_id + image from either multipart/form-data or application/json.

    Returns: (doctor_id, mode, payload)
      - mode == "multipart": payload has {"file_bytes": bytes, "filename": str}
      - mode == "json": payload has {"base64_value": str}
    """

    content_type = (request.headers.get("content-type") or "").lower()

    async def parse_json() -> tuple[str, Literal["json"], dict[str, Any]]:
        try:
            payload = await request.json()
        except Exception:
            raise HTTPException(status_code=400, detail={"status": "error", "reason": "invalid_json"})
        if not isinstance(payload, dict):
            raise HTTPException(status_code=400, detail={"status": "error", "reason": "invalid_json"})

        doctor_id_value = payload.get("doctor_id") or payload.get("doctorId")
        file_value = payload.get("file") or payload.get("image")

        if not doctor_id_value or not isinstance(doctor_id_value, str):
            raise HTTPException(status_code=400, detail={"status": "error", "reason": "missing_doctor_id"})
        if not file_value or not isinstance(file_value, str):
            raise HTTPException(status_code=400, detail={"status": "error", "reason": "invalid_image_input"})

        base64_value = _strip_data_url_prefix(file_value)
        return doctor_id_value, "json", {"base64_value": base64_value}

    async def parse_multipart() -> tuple[str, Literal["multipart"], dict[str, Any]]:
        try:
            form = await request.form()
        except Exception:
            raise HTTPException(status_code=400, detail={"status": "error", "reason": "invalid_multipart"})

        doctor_id_value = form.get("doctor_id") or form.get("doctorId")
        upload = form.get("file") or form.get("image")

        if not doctor_id_value or not isinstance(doctor_id_value, str):
            raise HTTPException(status_code=400, detail={"status": "error", "reason": "missing_doctor_id"})

        # Starlette returns UploadFile for file parts; anything else is invalid.
        file_obj = upload
        filename = getattr(file_obj, "filename", None)
        read_method = getattr(file_obj, "read", None)
        if not filename or not callable(read_method):
            raise HTTPException(status_code=400, detail={"status": "error", "reason": "invalid_image_input"})

        file_bytes = await file_obj.read()
        if not file_bytes:
            raise HTTPException(status_code=400, detail={"status": "error", "reason": "invalid_image_input"})

        return doctor_id_value, "multipart", {"file_bytes": file_bytes, "filename": filename or "upload.jpg"}

    if "application/json" in content_type:
        return await parse_json()
    if "multipart/form-data" in content_type or "application/x-www-form-urlencoded" in content_type:
        return await parse_multipart()

    # Fallback: try JSON first, then multipart.
    try:
        return await parse_json()
    except HTTPException:
        return await parse_multipart()


@app.get("/")
def index() -> FileResponse:
    return FileResponse("/app/static/index.html")


@app.get("/enroll")
def enroll_page() -> FileResponse:
    return FileResponse("/app/static/enroll.html")


@app.get("/doctor/{doctor_id}")
def doctor_status(doctor_id: str) -> JSONResponse:
    enrollment = store.get_enrollment(doctor_id)
    if enrollment is None:
        return JSONResponse(status_code=404, content={"doctor_id": doctor_id, "enrolled": False})
    return JSONResponse(
        status_code=200,
        content={
            "doctor_id": enrollment.doctor_id,
            "enrolled": True,
            "image_id": enrollment.image_id,
            "enrolled_at": enrollment.enrolled_at,
        },
    )


@app.get("/health")
def health() -> dict[str, Any]:
    compreface_reachable = client.ping()
    return {
        "status": "ok" if compreface_reachable else "degraded",
        "compreface_reachable": compreface_reachable,
        "thresholds": _thresholds(),
    }


@app.post("/enroll-doctor")
async def enroll_doctor(
    request: Request,
) -> JSONResponse:
    _require_thresholds_valid()

    if settings.enroll_admin_token:
        provided = request.headers.get("x-enroll-token", "")
        if provided != settings.enroll_admin_token:
            return JSONResponse(status_code=401, content={"status": "error", "reason": "unauthorized"})

    try:
        doctor_id_value, mode, data = await _parse_doctor_and_image(request)
        if mode == "json":
            resp = client.enroll_face_base64(subject=doctor_id_value, base64_value=data["base64_value"])
        else:
            resp = client.enroll_face_multipart(
                subject=doctor_id_value,
                file_bytes=data["file_bytes"],
                filename=data["filename"],
            )
    except HTTPException as e:
        # Normalize to existing response shape.
        return JSONResponse(status_code=e.status_code, content=e.detail)
    except CompreFaceError as e:
        return JSONResponse(status_code=502, content={"status": "error", "reason": e.kind})

    image_id = resp.get("image_id")
    if not image_id:
        return JSONResponse(status_code=502, content={"status": "error", "reason": "compreface_bad_response"})

    enrollment = store.upsert_enrollment(doctor_id=doctor_id_value, image_id=image_id)
    logger.info("enroll doctor_id=%s image_id=%s", enrollment.doctor_id, enrollment.image_id)
    return JSONResponse(status_code=200, content={"doctor_id": enrollment.doctor_id, "enrolled": True, "image_id": enrollment.image_id})


@app.post("/verify-doctor")
async def verify_doctor(
    request: Request,
) -> JSONResponse:
    _require_thresholds_valid()

    try:
        doctor_id_value, mode, data = await _parse_doctor_and_image(request)
    except HTTPException as e:
        return JSONResponse(status_code=e.status_code, content=e.detail)

    enrollment = store.get_enrollment(doctor_id_value)
    if enrollment is None:
        return JSONResponse(status_code=404, content={"status": "error", "reason": "doctor_not_enrolled"})

    try:
        if mode == "json":
            resp = client.verify_by_image_id_base64(
                image_id=enrollment.image_id,
                base64_value=data["base64_value"],
                limit=2,
            )
        else:
            resp = client.verify_by_image_id_multipart(
                image_id=enrollment.image_id,
                file_bytes=data["file_bytes"],
                filename=data["filename"] or "frame.jpg",
                limit=2,
            )
    except CompreFaceError as e:
        return JSONResponse(status_code=502, content={"status": "error", "reason": e.kind})

    return _format_verify_response(doctor_id_value, resp)


def _format_verify_response(doctor_id: str, compreface_payload: dict[str, Any]) -> JSONResponse:
    result = compreface_payload.get("result")
    if not isinstance(result, list):
        return JSONResponse(status_code=502, content={"status": "error", "reason": "compreface_bad_response"})

    if len(result) == 0:
        return JSONResponse(status_code=400, content={"status": "error", "reason": "no_face_detected"})
    if len(result) > 1:
        return JSONResponse(status_code=400, content={"status": "error", "reason": "multiple_faces_detected"})

    item = result[0]
    similarity = item.get("similarity")
    if not isinstance(similarity, (int, float)):
        return JSONResponse(status_code=502, content={"status": "error", "reason": "compreface_bad_response"})

    similarity_value = float(similarity)
    status, confidence_level = _tier(similarity_value)

    logger.info(
        "verify doctor_id=%s similarity=%.5f status=%s thresholds(match=%.2f warning=%.2f)",
        doctor_id,
        similarity_value,
        status,
        settings.match_threshold,
        settings.warning_threshold,
    )

    return JSONResponse(
        status_code=200,
        content={
            "status": status,
            "doctor_id": doctor_id,
            "similarity": similarity_value,
            "confidence_level": confidence_level,
            "thresholds": _thresholds(),
        },
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(_: Request, exc: Exception) -> JSONResponse:
    # Avoid leaking stack traces in responses.
    return JSONResponse(status_code=500, content={"status": "error", "reason": "internal_error"})
