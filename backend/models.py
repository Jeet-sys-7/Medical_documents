from pydantic import BaseModel, Field, EmailStr, ConfigDict, validator
from typing import Optional, List
from datetime import datetime, timezone
from enum import Enum

class UserRole(str, Enum):
    PATIENT = "patient"
    HOSPITAL = "hospital"
    DOCTOR = "doctor"

class ReportType(str, Enum):
    BLOOD_TEST = "blood_test"
    XRAY = "x_ray"
    MRI = "mri"
    CT_SCAN = "ct_scan"
    ULTRASOUND = "ultrasound"
    ECG = "ecg"
    PRESCRIPTION = "prescription"
    DISCHARGE_SUMMARY = "discharge_summary"
    OTHER = "other"

class UserCreate(BaseModel):
    name: str
    email: EmailStr
    password: str
    role: UserRole
    blood_group: Optional[str] = None
    allergies: Optional[str] = None
    emergency_contact: Optional[str] = None

class UserLogin(BaseModel):
    email: EmailStr
    password: str

class User(BaseModel):
    model_config = ConfigDict(extra="ignore")
    
    id: str
    name: str
    email: EmailStr
    role: UserRole
    blood_group: Optional[str] = None
    allergies: Optional[str] = None
    emergency_contact: Optional[str] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: User

class MedicalRecordUpload(BaseModel):
    patient_email: str
    report_type: ReportType
    doctor_name: Optional[str] = None
    department: Optional[str] = None
    notes: Optional[str] = None

class MedicalRecord(BaseModel):
    model_config = ConfigDict(extra="ignore")
    
    id: str
    patient_id: str
    patient_email: str
    uploaded_by: str
    uploaded_by_name: str
    file_url: str
    encrypted_key: str
    report_type: ReportType
    doctor_name: Optional[str] = None
    department: Optional[str] = None
    hospital_name: Optional[str] = None
    notes: Optional[str] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class AccessTokenCreate(BaseModel):
    expiry_minutes: int = 30
    doctor_email: Optional[str] = None

class AccessTokenModel(BaseModel):
    model_config = ConfigDict(extra="ignore")
    
    id: str
    patient_id: str
    token: str
    doctor_email: Optional[str] = None
    expiry_time: datetime
    is_active: bool = True
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class AccessLog(BaseModel):
    model_config = ConfigDict(extra="ignore")
    
    id: str
    patient_id: str
    accessed_by: str
    accessed_by_name: str
    access_type: str
    access_time: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class DoctorAccessRequest(BaseModel):
    access_token: str

class EmergencyProfile(BaseModel):
    name: str
    email: str
    blood_group: Optional[str]
    allergies: Optional[str]
    emergency_contact: Optional[str]
    qr_code: str
