from fastapi import FastAPI, Request, HTTPException, Form
from fastapi.responses import HTMLResponse, RedirectResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pathlib import Path
import os

app = FastAPI(title="PromptEdit", docs_url=None, redoc_url=None)

BASE_DIR = Path(os.getenv("PROMPTS_DIR", "/srv")).resolve()
TEMPLATES_DIR = Path(__file__).parent.parent / "templates"

templates = Jinja2Templates(directory=str(TEMPLATES_DIR))

# Ensure base dir exists
BASE_DIR.mkdir(parents=True, exist_ok=True)

# Security/path normalization helpers
def _normalize_relpath(p: str | None) -> str:
    # Convert Windows backslashes and strip leading slashes
    s = (p or "").replace("\\", "/").lstrip("/")
    # Disallow drive letters or attempts to escape base
    if ":" in s:
        raise HTTPException(status_code=400, detail="Invalid path")
    return s

def safe_path(relpath: str) -> Path:
    s = _normalize_relpath(relpath)
    candidate = (BASE_DIR / s).resolve()
    if BASE_DIR not in candidate.parents and candidate != BASE_DIR:
        raise HTTPException(status_code=400, detail="Invalid path")
    return candidate

@app.get("/healthz", response_class=PlainTextResponse)
async def healthz():
    return "ok"

@app.get("/", response_class=HTMLResponse)
async def index(request: Request, path: str | None = ""):
    target = safe_path(path or "")
    if not target.exists():
        raise HTTPException(status_code=404, detail="Not found")
    # If file, redirect to edit
    if target.is_file():
        rel = str(target.relative_to(BASE_DIR)).replace("\\", "/")
        return RedirectResponse(url=f"/edit?path={rel}")

    # List directory contents (files only: .txt, .md by default)
    entries: list[dict] = []
    for p in sorted(target.iterdir()):
        rel = str(p.relative_to(BASE_DIR)).replace("\\", "/")
        # Skip unsafe or invalid relative paths
        try:
            _ = safe_path(rel)
        except HTTPException:
            continue
        if p.is_dir():
            entries.append({
                "name": p.name + "/",
                "rel": rel,
                "is_dir": True,
            })
        else:
            # Show all files
            entries.append({
                "name": p.name,
                "rel": rel,
                "is_dir": False,
            })
    breadcrumbs = []
    relroot = Path(_normalize_relpath(path)) if path else Path("")
    parts = list(relroot.parts)
    crumb_path = ""
    breadcrumbs.append({"name": "prompts/", "rel": ""})
    for part in parts:
        crumb_path = f"{crumb_path}/{part}".strip("/")
        breadcrumbs.append({"name": part + "/", "rel": crumb_path})

    return templates.TemplateResponse("index.html", {
        "request": request,
        "entries": entries,
        "breadcrumbs": breadcrumbs,
        "current": (path or ""),
        "base_dir": str(BASE_DIR),
    })

@app.get("/edit", response_class=HTMLResponse)
async def edit(request: Request, path: str):
    target = safe_path(path)
    if not target.exists() or not target.is_file():
        raise HTTPException(status_code=404, detail="File not found")
    try:
        content = target.read_text(encoding="utf-8")
    except Exception:
        content = target.read_text(errors="ignore")
    parent_rel = str(target.parent.relative_to(BASE_DIR)).replace("\\", "/") if target.parent != BASE_DIR else ""
    return templates.TemplateResponse("edit.html", {
        "request": request,
        "path": path,
        "filename": target.name,
        "content": content,
        "parent_rel": parent_rel,
    })

@app.post("/save")
async def save(path: str = Form(...), content: str = Form(...)):
    target = safe_path(path)
    if not target.exists() or not target.is_file():
        raise HTTPException(status_code=404, detail="File not found")
    target.write_text(content, encoding="utf-8")
    return RedirectResponse(url=f"/edit?path={path}", status_code=303)

# Removed create-file feature per requirements

# Delete functionality intentionally disabled per requirements.

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=int(os.getenv("PORT", "8080")), reload=False)
