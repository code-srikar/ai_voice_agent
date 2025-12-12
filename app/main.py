from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.core.config import get_settings
from app.core.logging import setup_logging
from app.api import routes_agent, routes_llm, routes_streaming

settings = get_settings()
setup_logging()

app = FastAPI(title=settings.PROJECT_NAME)

app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})

# Non-streaming routes (main branch)
app.include_router(routes_llm.router)
app.include_router(routes_agent.router)

# Streaming routes (streaming branch)
app.include_router(routes_streaming.router)
