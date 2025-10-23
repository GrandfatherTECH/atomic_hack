from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import structure
from app.api.routes import slides

app = FastAPI()

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "https://present.ruka.me",  # Production frontend
        "http://localhost:3000",    # Local development
        "http://localhost:5173",    # Vite default port
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(structure.router, prefix="/api/v1/projects", tags=["Structure"])
app.include_router(slides.router, prefix="/api/v1/slides", tags=["Slides"])