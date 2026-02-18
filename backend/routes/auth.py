from fastapi import APIRouter, HTTPException, status, Request
from models import UserCreate, UserLogin, User, TokenResponse
from utils.auth import hash_password, verify_password, create_access_token
import uuid
from datetime import datetime, timezone, timedelta

router = APIRouter(prefix="/auth", tags=["auth"])

@router.post("/register", response_model=TokenResponse)
async def register(user_data: UserCreate, request: Request):
    """Register a new user"""
    db = request.app.state.db
    
    # Check if user already exists
    existing_user = await db.users.find_one({"email": user_data.email})
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered"
        )
    
    # Create user
    user_id = str(uuid.uuid4())
    hashed_password = hash_password(user_data.password)
    
    user_dict = {
        "id": user_id,
        "name": user_data.name,
        "email": user_data.email,
        "password": hashed_password,
        "role": user_data.role,
        "blood_group": user_data.blood_group,
        "allergies": user_data.allergies,
        "emergency_contact": user_data.emergency_contact,
        "created_at": datetime.now(timezone.utc).isoformat()
    }
    
    await db.users.insert_one(user_dict)
    
    # Create access token
    access_token = create_access_token(
        data={"sub": user_id, "email": user_data.email, "role": user_data.role},
        expires_delta=timedelta(days=7)
    )
    
    # Return user without password
    user_dict.pop("password")
    user_dict.pop("_id")
    user_dict["created_at"] = datetime.fromisoformat(user_dict["created_at"])
    
    return TokenResponse(
        access_token=access_token,
        user=User(**user_dict)
    )

@router.post("/login", response_model=TokenResponse)
async def login(credentials: UserLogin, request: Request):
    """Login user"""
    db = request.app.state.db
    
    # Find user
    user = await db.users.find_one({"email": credentials.email})
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password"
        )
    
    # Verify password
    if not verify_password(credentials.password, user["password"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password"
        )
    
    # Create access token
    access_token = create_access_token(
        data={"sub": user["id"], "email": user["email"], "role": user["role"]},
        expires_delta=timedelta(days=7)
    )
    
    # Return user without password
    user.pop("password")
    user.pop("_id")
    if isinstance(user["created_at"], str):
        user["created_at"] = datetime.fromisoformat(user["created_at"])
    
    return TokenResponse(
        access_token=access_token,
        user=User(**user)
    )
