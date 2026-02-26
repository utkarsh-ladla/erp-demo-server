from dotenv import load_dotenv
import os

load_dotenv()

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
import os
from contextlib import asynccontextmanager
from fastapi.openapi.utils import get_openapi
from app.api.v1 import user_controller, auth_controller, sales_controller, production_controller, stock_controller, transport_controller, office_controller, dealer_controller, reports_controller, telecaller_controller, dashboard_controller

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    print("Starting up: Initializing database pool...")
    init_db_pool()
    
    # Pre-generate and cache OpenAPI schema
    schema = get_openapi(
        title=app.title,
        version=app.version,
        openapi_version=app.openapi_version,
        description=app.description,
        routes=app.routes,
    )
    app.openapi_schema = schema
    print("OpenAPI schema cached")
    
    yield
    
    # Shutdown
    print("Shutting down: Closing database pool...")
    close_db_pool()

app = FastAPI(
    title="ERP Backend API",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/api/docs",
    openapi_url="/api/openapi.json"
)

# CORS Configuration
origins = [
        "https://dhonisurf.xyz",
        "https://www.dhonisurf.xyz",
        "*"
      ]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

from app.middlewares.response_wrapper import ResponseWrapperMiddleware
from app.core.database import init_db_pool, close_db_pool

app.add_middleware(ResponseWrapperMiddleware)

# Database Connection Pool Management is now handled by lifespan

# Static Files (Uploads)
# Public access to uploads has been disabled for security.
# Media files are now served through authorized API endpoints.
# app.mount("/app/uploads", StaticFiles(directory=uploads_path), name="uploads")

# Register routers
app.include_router(user_controller.router, prefix="/api/v1")
app.include_router(auth_controller.router, prefix="/api/v1")
app.include_router(sales_controller.router, prefix="/api/v1")
app.include_router(production_controller.router, prefix="/api/v1")
app.include_router(stock_controller.router, prefix="/api/v1")
app.include_router(transport_controller.router, prefix="/api/v1")
app.include_router(office_controller.router, prefix="/api/v1")
app.include_router(dealer_controller.router, prefix="/api")
app.include_router(reports_controller.router, prefix="/api/v1")
app.include_router(telecaller_controller.router, prefix="/api/v1")
app.include_router(dashboard_controller.router, prefix="/api/v1")

@app.get("/")
def root():
    return {
        "status": "running",
        "service": "ERP Backend"
    }
