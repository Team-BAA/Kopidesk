from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles

from backend.brief_email import router as email_router
from backend.brief_translations import router as translation_router
from backend.desk_approval import router as approval_router
from backend.desk_proposals import router as desk_router
from backend.models import AudioFile, Brief, DeskSummary, EnglishVoice, SourceHealth, Story
from backend.news_collection import router as collection_router
from backend.outage_demo import router as outage_router
from backend.planted_error import router as planted_error_router
from backend.replacements import router as replacement_router
from backend.storage import BriefStore, database_path
from backend.story_questions import StoryAnswer, StoryQuestion, answer_question


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.brief_store = BriefStore(database_path())
    yield


app = FastAPI(
    title="KopiDesk",
    lifespan=lifespan,
    description="Load the offline sample with `uv run python -m backend.load_sample` "
    "and use desk ID `sample-data-centres`.",
)


@app.get("/desks")
def list_readable_desks(request: Request) -> list[DeskSummary]:
    return request.app.state.brief_store.desks_with_briefs()


def current_brief(
    desk_id: str, request: Request, edition: Literal["current", "normal"] = "current", brief_id: str | None = None
) -> Brief:
    store = request.app.state.brief_store
    if brief_id:
        brief = store.load_brief(desk_id, brief_id)
    elif edition == "normal":
        brief = store.latest_brief(desk_id)
    else:
        brief = store.current_brief(desk_id)
    if brief is None:
        raise HTTPException(status_code=404, detail="No current brief for this desk")
    return brief


CurrentBrief = Annotated[Brief, Depends(current_brief)]


@app.get("/desks/{desk_id}/brief")
def read_brief(brief: CurrentBrief) -> Brief:
    return brief


@app.get("/desks/{desk_id}/stories/{story_id}")
def read_story(story_id: str, brief: CurrentBrief) -> Story:
    for story in brief.stories:
        if story.id == story_id:
            return story
    raise HTTPException(status_code=404, detail="Story is absent from the current brief")


@app.post("/desks/{desk_id}/stories/{story_id}/questions")
async def ask_story(question: StoryQuestion, story: Annotated[Story, Depends(read_story)]) -> StoryAnswer:
    return await answer_question(story, question.question)


@app.get("/desks/{desk_id}/source-health")
def read_source_health(brief: CurrentBrief) -> list[SourceHealth]:
    return brief.source_health


@app.get("/desks/audio/{digest}/voices")
def audio_voices(digest: str, request: Request) -> dict[EnglishVoice, AudioFile]:
    return request.app.state.brief_store.available_voices(digest)


@app.get("/desks/audio/{digest}.wav", include_in_schema=False)
def read_audio(digest: str, request: Request) -> Response:
    wav = request.app.state.brief_store.read_anchor_wav(digest)
    if wav is None:
        raise HTTPException(404, "Audio recording not found.")
    return Response(content=wav, media_type="audio/wav")


# Match the literal /brief and /source-health suffixes before /drafts/{draft_id}.
app.include_router(translation_router)
app.include_router(email_router)
app.include_router(outage_router)
app.include_router(replacement_router)
app.include_router(approval_router)
app.include_router(collection_router)
app.include_router(desk_router)
app.include_router(planted_error_router)


static_dir = Path(__file__).with_name("static")
app.mount("/assets", StaticFiles(directory=static_dir / "assets", check_dir=False), name="assets")


@app.get("/", include_in_schema=False)
@app.get("/setup", include_in_schema=False)
def frontend_page() -> FileResponse:
    return FileResponse(static_dir / "index.html")
