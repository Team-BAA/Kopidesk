from fastapi import FastAPI

from backend.desk_proposals import router as desk_router

app = FastAPI(title="Industry Desk")
app.include_router(desk_router)
