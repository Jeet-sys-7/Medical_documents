from fastapi import FastAPI, APIRouter
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from routes import auth, patient, hospital, doctor

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# Create the main app
app = FastAPI(title="MediSync API", version="1.0.0")

# Store db in app state
app.state.db = db

# Create API router
api_router = APIRouter(prefix="/api")

# Health check
@api_router.get("/")
async def root():
    return {"message": "MediSync API is running", "version": "1.0.0"}

# Include routers
api_router.include_router(auth.router)
api_router.include_router(patient.router)
api_router.include_router(hospital.router)
api_router.include_router(doctor.router)

# Include API router in main app
app.include_router(api_router)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

@app.on_event("startup")
async def startup_event():
    logger.info("MediSync API starting up...")
    # Create indexes
    await db.users.create_index("email", unique=True)
    await db.users.create_index("id")
    await db.medical_records.create_index("patient_id")
    await db.medical_records.create_index("id")
    await db.access_tokens.create_index("token")
    await db.access_tokens.create_index("patient_id")
    logger.info("Database indexes created")

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()
    logger.info("MediSync API shutting down...")
