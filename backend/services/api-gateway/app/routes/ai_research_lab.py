from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.services import ai_research_lab as service

router = APIRouter(prefix="/ai-research-lab", tags=["AI Research Lab"])


class ParseRequest(BaseModel):
    text: str = Field(min_length=1, max_length=500_000)


class ProcessRequest(BaseModel):
    text: str = Field(min_length=1, max_length=500_000)
    fields: dict[str, Any] = Field(default_factory=dict)


@router.post("/parse")
def parse(request: ParseRequest):
    parsed = service.parse_research(request.text)
    return {"parsed": parsed, "validation": service.validate_research(parsed)}


@router.post("")
def create_report(request: ProcessRequest):
    parsed = service.parse_research(request.text)
    parsed.update({key: value for key, value in request.fields.items() if value not in (None, "")})
    return service.save_report(parsed, request.text)


@router.get("")
def reports():
    return {"reports": service.list_reports()}


@router.get("/{report_id}")
def report(report_id: str):
    result = service.get_report(report_id)
    if result is None:
        raise HTTPException(status_code=404, detail="Research report not found.")
    return result


@router.delete("/{report_id}")
def remove_report(report_id: str):
    if not service.delete_report(report_id):
        raise HTTPException(status_code=404, detail="Research report not found.")
    return {"deleted": True}
