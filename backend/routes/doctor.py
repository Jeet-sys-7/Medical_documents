from fastapi import APIRouter, HTTPException, status, Request, Depends
from fastapi.security import HTTPAuthorizationCredentials
from middleware.auth_middleware import security, require_role
from models import DoctorAccessRequest, MedicalRecord, AccessLog
from utils.crypto import string_to_key, decrypt_file
import uuid
from datetime import datetime, timezone
from typing import List
from fastapi.responses import Response

router = APIRouter(prefix="/doctor", tags=["doctor"])

@router.post("/access")
async def verify_access_token(
    request: Request,
    access_request: DoctorAccessRequest,
    credentials: HTTPAuthorizationCredentials = Depends(security)
):
    """Verify access token and grant access to patient records"""
    user = await require_role(["doctor"])(request, credentials)
    db = request.app.state.db
    
    # Find token
    token_doc = await db.access_tokens.find_one(
        {"token": access_request.access_token, "is_active": True},
        {"_id": 0}
    )
    
    if not token_doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Invalid or revoked access token"
        )
    
    # Check expiry
    expiry_time = datetime.fromisoformat(token_doc["expiry_time"]) if isinstance(token_doc["expiry_time"], str) else token_doc["expiry_time"]
    if expiry_time < datetime.now(timezone.utc):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access token has expired"
        )
    
    # Check if token is for specific doctor
    if token_doc.get("doctor_email") and token_doc["doctor_email"] != user["email"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This token is not assigned to you"
        )
    
    # Log access
    log_dict = {
        "id": str(uuid.uuid4()),
        "patient_id": token_doc["patient_id"],
        "accessed_by": user["id"],
        "accessed_by_name": user["name"],
        "access_type": "doctor_token_access",
        "access_time": datetime.now(timezone.utc).isoformat()
    }
    await db.access_logs.insert_one(log_dict)
    
    return {
        "message": "Access granted",
        "patient_id": token_doc["patient_id"],
        "expires_at": expiry_time.isoformat()
    }

@router.get("/records/{patient_id}", response_model=List[MedicalRecord])
async def get_patient_records(
    request: Request,
    patient_id: str,
    access_token: str,
    credentials: HTTPAuthorizationCredentials = Depends(security)
):
    """Get patient records using access token"""
    user = await require_role(["doctor"])(request, credentials)
    db = request.app.state.db
    
    # Verify token
    token_doc = await db.access_tokens.find_one(
        {"token": access_token, "patient_id": patient_id, "is_active": True},
        {"_id": 0}
    )
    
    if not token_doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Invalid access token"
        )
    
    # Check expiry
    expiry_time = datetime.fromisoformat(token_doc["expiry_time"]) if isinstance(token_doc["expiry_time"], str) else token_doc["expiry_time"]
    if expiry_time < datetime.now(timezone.utc):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access token has expired"
        )
    
    # Get records
    records = await db.medical_records.find(
        {"patient_id": patient_id},
        {"_id": 0, "encrypted_key": 0}  # Don't send encryption key
    ).sort("created_at", -1).to_list(1000)
    
    for record in records:
        if isinstance(record["created_at"], str):
            record["created_at"] = datetime.fromisoformat(record["created_at"])
    
    # Log access
    log_dict = {
        "id": str(uuid.uuid4()),
        "patient_id": patient_id,
        "accessed_by": user["id"],
        "accessed_by_name": user["name"],
        "access_type": "view_records",
        "access_time": datetime.now(timezone.utc).isoformat()
    }
    await db.access_logs.insert_one(log_dict)
    
    return records

@router.get("/download/{patient_id}/{record_id}")
async def download_patient_record(
    request: Request,
    patient_id: str,
    record_id: str,
    access_token: str,
    credentials: HTTPAuthorizationCredentials = Depends(security)
):
    """Download patient record using access token"""
    user = await require_role(["doctor"])(request, credentials)
    db = request.app.state.db
    
    # Verify token
    token_doc = await db.access_tokens.find_one(
        {"token": access_token, "patient_id": patient_id, "is_active": True},
        {"_id": 0}
    )
    
    if not token_doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Invalid access token"
        )
    
    # Check expiry
    expiry_time = datetime.fromisoformat(token_doc["expiry_time"]) if isinstance(token_doc["expiry_time"], str) else token_doc["expiry_time"]
    if expiry_time < datetime.now(timezone.utc):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access token has expired"
        )
    
    # Get record
    record = await db.medical_records.find_one(
        {"id": record_id, "patient_id": patient_id},
        {"_id": 0}
    )
    
    if not record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Record not found"
        )
    
    # Read and decrypt file
    with open(record["file_url"], 'rb') as f:
        encrypted_data = f.read()
    
    encryption_key = string_to_key(record["encrypted_key"])
    decrypted_data = decrypt_file(encrypted_data, encryption_key)
    
    # Log access
    log_dict = {
        "id": str(uuid.uuid4()),
        "patient_id": patient_id,
        "accessed_by": user["id"],
        "accessed_by_name": user["name"],
        "access_type": "download_record",
        "access_time": datetime.now(timezone.utc).isoformat()
    }
    await db.access_logs.insert_one(log_dict)
    
    return Response(
        content=decrypted_data,
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename=medical_record_{record_id}.pdf"}
    )
