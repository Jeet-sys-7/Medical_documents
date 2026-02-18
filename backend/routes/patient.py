from fastapi import APIRouter, HTTPException, status, Request, Depends, UploadFile, File, Form
from fastapi.security import HTTPAuthorizationCredentials
from middleware.auth_middleware import security, require_role
from models import MedicalRecord, AccessTokenCreate, AccessTokenModel, AccessLog, EmergencyProfile, ReportType
from utils.crypto import generate_encryption_key, encrypt_file, key_to_string, string_to_key, decrypt_file
import uuid
from datetime import datetime, timezone, timedelta
import secrets
import os
import qrcode
import io
import base64
from typing import List

router = APIRouter(prefix="/patient", tags=["patient"])

UPLOAD_DIR = "/app/backend/uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)

@router.get("/records", response_model=List[MedicalRecord])
async def get_patient_records(
    request: Request,
    credentials: HTTPAuthorizationCredentials = Depends(security)
):
    """Get all medical records for a patient"""
    user = await require_role(["patient"])(request, credentials)
    db = request.app.state.db
    
    records = await db.medical_records.find(
        {"patient_id": user["id"]},
        {"_id": 0}
    ).sort("created_at", -1).to_list(1000)
    
    for record in records:
        if isinstance(record["created_at"], str):
            record["created_at"] = datetime.fromisoformat(record["created_at"])
    
    return records

@router.post("/upload", response_model=MedicalRecord)
async def upload_personal_document(
    request: Request,
    file: UploadFile = File(...),
    report_type: str = Form(...),
    doctor_name: str = Form(None),
    notes: str = Form(None),
    credentials: HTTPAuthorizationCredentials = Depends(security)
):
    """Patient uploads their own document"""
    user = await require_role(["patient"])(request, credentials)
    db = request.app.state.db
    
    if not file.filename.endswith('.pdf'):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only PDF files are allowed"
        )
    
    # Read file data
    file_data = await file.read()
    
    # Generate encryption key and encrypt file
    encryption_key = generate_encryption_key()
    encrypted_data = encrypt_file(file_data, encryption_key)
    
    # Save encrypted file
    file_id = str(uuid.uuid4())
    file_path = os.path.join(UPLOAD_DIR, f"{file_id}.enc")
    with open(file_path, 'wb') as f:
        f.write(encrypted_data)
    
    # Create record
    record_dict = {
        "id": file_id,
        "patient_id": user["id"],
        "patient_email": user["email"],
        "uploaded_by": user["id"],
        "uploaded_by_name": user["name"],
        "file_url": file_path,
        "encrypted_key": key_to_string(encryption_key),
        "report_type": report_type,
        "doctor_name": doctor_name,
        "department": None,
        "hospital_name": "Self-uploaded",
        "notes": notes,
        "created_at": datetime.now(timezone.utc).isoformat()
    }
    
    await db.medical_records.insert_one(record_dict)
    
    record_dict.pop("_id")
    record_dict["created_at"] = datetime.fromisoformat(record_dict["created_at"])
    
    return MedicalRecord(**record_dict)

@router.post("/generate-token", response_model=AccessTokenModel)
async def generate_access_token(
    request: Request,
    token_data: AccessTokenCreate,
    credentials: HTTPAuthorizationCredentials = Depends(security)
):
    """Generate time-limited access token for doctors"""
    user = await require_role(["patient"])(request, credentials)
    db = request.app.state.db
    
    # Generate random token
    access_token = secrets.token_urlsafe(32)
    expiry_time = datetime.now(timezone.utc) + timedelta(minutes=token_data.expiry_minutes)
    
    token_dict = {
        "id": str(uuid.uuid4()),
        "patient_id": user["id"],
        "token": access_token,
        "doctor_email": token_data.doctor_email,
        "expiry_time": expiry_time.isoformat(),
        "is_active": True,
        "created_at": datetime.now(timezone.utc).isoformat()
    }
    
    await db.access_tokens.insert_one(token_dict)
    
    token_dict.pop("_id")
    token_dict["expiry_time"] = datetime.fromisoformat(token_dict["expiry_time"])
    token_dict["created_at"] = datetime.fromisoformat(token_dict["created_at"])
    
    return AccessTokenModel(**token_dict)

@router.delete("/revoke-token/{token_id}")
async def revoke_access_token(
    request: Request,
    token_id: str,
    credentials: HTTPAuthorizationCredentials = Depends(security)
):
    """Revoke an access token"""
    user = await require_role(["patient"])(request, credentials)
    db = request.app.state.db
    
    result = await db.access_tokens.update_one(
        {"id": token_id, "patient_id": user["id"]},
        {"$set": {"is_active": False}}
    )
    
    if result.matched_count == 0:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Token not found"
        )
    
    return {"message": "Token revoked successfully"}

@router.get("/tokens", response_model=List[AccessTokenModel])
async def get_access_tokens(
    request: Request,
    credentials: HTTPAuthorizationCredentials = Depends(security)
):
    """Get all access tokens for patient"""
    user = await require_role(["patient"])(request, credentials)
    db = request.app.state.db
    
    tokens = await db.access_tokens.find(
        {"patient_id": user["id"]},
        {"_id": 0}
    ).sort("created_at", -1).to_list(100)
    
    for token in tokens:
        if isinstance(token["expiry_time"], str):
            token["expiry_time"] = datetime.fromisoformat(token["expiry_time"])
        if isinstance(token["created_at"], str):
            token["created_at"] = datetime.fromisoformat(token["created_at"])
    
    return tokens

@router.get("/access-logs", response_model=List[AccessLog])
async def get_access_logs(
    request: Request,
    credentials: HTTPAuthorizationCredentials = Depends(security)
):
    """Get access logs for patient"""
    user = await require_role(["patient"])(request, credentials)
    db = request.app.state.db
    
    logs = await db.access_logs.find(
        {"patient_id": user["id"]},
        {"_id": 0}
    ).sort("access_time", -1).to_list(100)
    
    for log in logs:
        if isinstance(log["access_time"], str):
            log["access_time"] = datetime.fromisoformat(log["access_time"])
    
    return logs

@router.get("/emergency-profile", response_model=EmergencyProfile)
async def get_emergency_profile(
    request: Request,
    credentials: HTTPAuthorizationCredentials = Depends(security)
):
    """Get emergency profile with QR code"""
    user = await require_role(["patient"])(request, credentials)
    
    # Generate QR code
    qr_data = f"MediSync Emergency Profile\nName: {user['name']}\nEmail: {user['email']}\nBlood Group: {user.get('blood_group', 'N/A')}\nAllergies: {user.get('allergies', 'None')}\nEmergency Contact: {user.get('emergency_contact', 'N/A')}"
    
    qr = qrcode.QRCode(version=1, box_size=10, border=5)
    qr.add_data(qr_data)
    qr.make(fit=True)
    
    img = qr.make_image(fill_color="black", back_color="white")
    
    # Convert to base64
    buffered = io.BytesIO()
    img.save(buffered, format="PNG")
    img_str = base64.b64encode(buffered.getvalue()).decode()
    
    return EmergencyProfile(
        name=user["name"],
        email=user["email"],
        blood_group=user.get("blood_group"),
        allergies=user.get("allergies"),
        emergency_contact=user.get("emergency_contact"),
        qr_code=f"data:image/png;base64,{img_str}"
    )

@router.get("/download/{record_id}")
async def download_record(
    request: Request,
    record_id: str,
    credentials: HTTPAuthorizationCredentials = Depends(security)
):
    """Download and decrypt a medical record"""
    from fastapi.responses import Response
    
    user = await require_role(["patient"])(request, credentials)
    db = request.app.state.db
    
    record = await db.medical_records.find_one(
        {"id": record_id, "patient_id": user["id"]},
        {"_id": 0}
    )
    
    if not record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Record not found"
        )
    
    # Read encrypted file
    with open(record["file_url"], 'rb') as f:
        encrypted_data = f.read()
    
    # Decrypt file
    encryption_key = string_to_key(record["encrypted_key"])
    decrypted_data = decrypt_file(encrypted_data, encryption_key)
    
    return Response(
        content=decrypted_data,
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename=medical_record_{record_id}.pdf"}
    )
