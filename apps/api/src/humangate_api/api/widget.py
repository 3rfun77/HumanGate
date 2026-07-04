from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

router = APIRouter(tags=["widget"])


@router.get("/widget.js", include_in_schema=False)
async def widget_js() -> FileResponse:
    widget_path = _find_widget_file()
    if widget_path is None:
        raise HTTPException(status_code=404, detail="Widget bundle was not found.")
    return FileResponse(
        widget_path,
        media_type="application/javascript; charset=utf-8",
        headers={"Cache-Control": "public, max-age=300"},
    )


def _find_widget_file() -> Path | None:
    current = Path(__file__).resolve()
    for parent in current.parents:
        candidate = parent / "packages" / "js-widget" / "browser" / "widget.js"
        if candidate.exists():
            return candidate
    return None
