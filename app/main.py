"""SheepGate: one launcher page for every Sheep app."""
import asyncio
import os
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.templating import Jinja2Templates

from app.auth import AuthSettings, install_auth
from app.checker import Checker
from app.config import load_apps
from logic import status as st

ROOT = Path(__file__).resolve().parent.parent
TEMPLATES = Jinja2Templates(directory=str(ROOT / "templates"))
VERSION = (ROOT / "VERSION").read_text().strip() if (ROOT / "VERSION").exists() else "0.1.0"


def create_app(apps=None, settings=None, checker=None, background=True) -> FastAPI:
    apps = apps if apps is not None else load_apps()
    checker = checker or Checker(apps, state_file=os.path.join(os.environ.get("DATA_DIR", "data"), "state.json"))

    @asynccontextmanager
    async def lifespan(_app):
        task = asyncio.create_task(checker.run_forever()) if background else None
        yield
        if task:
            task.cancel()

    app = FastAPI(title="SheepGate", lifespan=lifespan)
    install_auth(app, settings or AuthSettings.from_env())
    app.state.checker = checker

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok", "version": VERSION}

    @app.get("/", response_class=HTMLResponse)
    def home(request: Request):
        views = checker.views()
        now = datetime.now(st.TZ)
        name = request.state.name or request.state.user.split("@")[0].title()
        ctx = {"apps": views, "summary": st.summary(views), "checked": checker.checked_ago(), "email": request.state.user,
               "initial": request.state.user[:1].upper(), "greeting": st.greeting(now.hour, name), "version": VERSION}
        return TEMPLATES.TemplateResponse(request, "index.html", ctx)

    @app.get("/api/status")
    def api_status():
        views = checker.views()
        return {"apps": views, "summary": st.summary(views), "checked": checker.checked_ago()}

    for fname, mime in (("manifest.webmanifest", "application/manifest+json"), ("icon-192.png", None), ("icon-512.png", None),
                        ("apple-touch-icon.png", None), ("shield.svg", None)):
        def serve(f=fname, m=mime):
            return FileResponse(ROOT / "static" / f, media_type=m)
        app.add_api_route("/" + fname, serve, methods=["GET"], include_in_schema=False)
    return app


app = create_app()
