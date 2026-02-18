from fastapi import APIRouter, HTTPException, status, Request, Depends, UploadFile, File, Form
from fastapi.security import HTTPAuthorizationCredentials
from middleware.auth_middleware import security, require_role
from models import MedicalRecord, MedicalRecordUpload, ReportType
from utils.crypto import generate_encryption_key, encrypt_file, key_to_string
import uuid
from datetime import datetime, timezone, timedelta
import os
from typing import List

router = APIRouter(prefix="/hospital", tags=["hospital"])

UPLOAD_DIR = "/app/backend/uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)

@router.post("/upload", response_model=MedicalRecord)
async def upload_patient_report(
    request: Request,
    file: UploadFile = File(...),
    patient_email: str = Form(...),
    report_type: str = Form(...),
    doctor_name: str = Form(None),
    department: str = Form(None),
    notes: str = Form(None),
    credentials: HTTPAuthorizationCredentials = Depends(security)
):
    """Hospital uploads patient report"""
    user = await require_role(["hospital"])(request, credentials)
    db = request.app.state.db
    
    if not file.filename.endswith('.pdf'):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only PDF files are allowed"
        )
    
    # Find patient
    patient = await db.users.find_one({"email": patient_email, "role": "patient"})
    if not patient:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Patient not found"
        )
    
    # Check for duplicate tests within 7 days
    seven_days_ago = datetime.now(timezone.utc) - timedelta(days=7)
    duplicate_check = await db.medical_records.find_one({
        "patient_id": patient["id"],
        "report_type": report_type,
        "created_at": {"$gte": seven_days_ago.isoformat()}
    })
    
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
        "patient_id": patient["id"],
        "patient_email": patient_email,
        "uploaded_by": user["id"],
        "uploaded_by_name": user["name"],
        "file_url": file_path,
        "encrypted_key": key_to_string(encryption_key),
        "report_type": report_type,
        "doctor_name": doctor_name,
        "department": department,
        "hospital_name": user["name"],
        "notes": notes,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "duplicate_warning": bool(duplicate_check)
    }
    
    await db.medical_records.insert_one(record_dict)
    
    record_dict.pop("_id")
    record_dict.pop("duplicate_warning", None)
    record_dict["created_at"] = datetime.fromisoformat(record_dict["created_at"])
    
    response_data = MedicalRecord(**record_dict)
    
    if duplicate_check:
        return HTTPException(
            status_code=status.HTTP_201_CREATED,
            detail="Record uploaded successfully. Warning: Similar test was uploaded within the last 7 days."
        )
    
    return response_data

@router.get("/records", response_model=List[MedicalRecord])
async def get_hospital_uploads(
    request: Request,
    credentials: HTTPAuthorizationCredentials = Depends(security)
):
    """Get all records uploaded by this hospital"""
    user = await require_role(["hospital"])(request, credentials)
    db = request.app.state.db
    
    records = await db.medical_records.find(
        {"uploaded_by": user["id"]},
        {"_id": 0}
    ).sort("created_at", -1).to_list(1000)
    
    for record in records:
        if isinstance(record["created_at"], str):
            record["created_at"] = datetime.fromisoformat(record["created_at"])
    
    return records
