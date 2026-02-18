import requests
import sys
import json
import io
from datetime import datetime
import time

class MediSyncAPITester:
    def __init__(self, base_url="https://mediunify.preview.emergentagent.com"):
        self.base_url = base_url
        self.patient_token = None
        self.hospital_token = None
        self.doctor_token = None
        self.patient_id = None
        self.hospital_id = None
        self.doctor_id = None
        self.access_token = None
        self.record_id = None
        self.tests_run = 0
        self.tests_passed = 0

    def run_test(self, name, method, endpoint, expected_status, data=None, files=None, headers=None):
        """Run a single API test"""
        url = f"{self.base_url}/api/{endpoint}"
        test_headers = {'Content-Type': 'application/json'}
        
        if headers:
            test_headers.update(headers)
        
        if files:
            # Remove Content-Type for file uploads
            test_headers.pop('Content-Type', None)

        self.tests_run += 1
        print(f"\n🔍 Testing {name}...")
        print(f"   URL: {url}")
        
        try:
            if method == 'GET':
                response = requests.get(url, headers=test_headers)
            elif method == 'POST':
                if files:
                    response = requests.post(url, data=data, files=files, headers=test_headers)
                else:
                    response = requests.post(url, json=data, headers=test_headers)
            elif method == 'DELETE':
                response = requests.delete(url, headers=test_headers)

            success = response.status_code == expected_status
            if success:
                self.tests_passed += 1
                print(f"✅ Passed - Status: {response.status_code}")
                try:
                    return success, response.json()
                except:
                    return success, {}
            else:
                print(f"❌ Failed - Expected {expected_status}, got {response.status_code}")
                try:
                    error_detail = response.json()
                    print(f"   Error: {error_detail}")
                except:
                    print(f"   Error: {response.text}")

            return success, {}

        except Exception as e:
            print(f"❌ Failed - Error: {str(e)}")
            return False, {}

    def test_health_check(self):
        """Test API health check"""
        return self.run_test("API Health Check", "GET", "", 200)

    def test_patient_registration(self):
        """Test patient registration"""
        patient_data = {
            "name": "John Doe",
            "email": "patient.test@medisync.com",
            "password": "Patient123!",
            "role": "patient",
            "blood_group": "O+",
            "allergies": "Penicillin",
            "emergency_contact": "+1 234 567 8900"
        }
        
        success, response = self.run_test(
            "Patient Registration",
            "POST",
            "auth/register",
            200,
            data=patient_data
        )
        
        if success and 'access_token' in response:
            self.patient_token = response['access_token']
            self.patient_id = response['user']['id']
            print(f"   Patient ID: {self.patient_id}")
            return True
        return False

    def test_patient_login(self):
        """Test patient login"""
        login_data = {
            "email": "patient.test@medisync.com",
            "password": "Patient123!"
        }
        
        success, response = self.run_test(
            "Patient Login",
            "POST",
            "auth/login",
            200,
            data=login_data
        )
        
        if success and 'access_token' in response:
            self.patient_token = response['access_token']
            return True
        return False

    def test_hospital_registration(self):
        """Test hospital registration"""
        hospital_data = {
            "name": "City General Hospital",
            "email": "hospital.test@medisync.com",
            "password": "Hospital123!",
            "role": "hospital"
        }
        
        success, response = self.run_test(
            "Hospital Registration",
            "POST",
            "auth/register",
            200,
            data=hospital_data
        )
        
        if success and 'access_token' in response:
            self.hospital_token = response['access_token']
            self.hospital_id = response['user']['id']
            print(f"   Hospital ID: {self.hospital_id}")
            return True
        return False

    def test_doctor_registration(self):
        """Test doctor registration"""
        doctor_data = {
            "name": "Dr. Michael Johnson",
            "email": "doctor.test@medisync.com",
            "password": "Doctor123!",
            "role": "doctor"
        }
        
        success, response = self.run_test(
            "Doctor Registration",
            "POST",
            "auth/register",
            200,
            data=doctor_data
        )
        
        if success and 'access_token' in response:
            self.doctor_token = response['access_token']
            self.doctor_id = response['user']['id']
            print(f"   Doctor ID: {self.doctor_id}")
            return True
        return False

    def test_hospital_upload_report(self):
        """Test hospital uploading patient report"""
        if not self.hospital_token:
            print("❌ Hospital token not available")
            return False

        # Create a dummy PDF file
        pdf_content = b"%PDF-1.4\n1 0 obj\n<<\n/Type /Catalog\n/Pages 2 0 R\n>>\nendobj\n2 0 obj\n<<\n/Type /Pages\n/Kids [3 0 R]\n/Count 1\n>>\nendobj\n3 0 obj\n<<\n/Type /Page\n/Parent 2 0 R\n/MediaBox [0 0 612 792]\n>>\nendobj\nxref\n0 4\n0000000000 65535 f \n0000000009 00000 n \n0000000074 00000 n \n0000000120 00000 n \ntrailer\n<<\n/Size 4\n/Root 1 0 R\n>>\nstartxref\n179\n%%EOF"
        
        files = {
            'file': ('test_report.pdf', io.BytesIO(pdf_content), 'application/pdf')
        }
        
        form_data = {
            'patient_email': 'patient.test@medisync.com',
            'report_type': 'blood_test',
            'doctor_name': 'Dr. Sarah Smith',
            'department': 'Cardiology',
            'notes': 'Regular checkup - all parameters normal'
        }
        
        headers = {'Authorization': f'Bearer {self.hospital_token}'}
        
        success, response = self.run_test(
            "Hospital Upload Report",
            "POST",
            "hospital/upload",
            200,
            data=form_data,
            files=files,
            headers=headers
        )
        
        if success and 'id' in response:
            self.record_id = response['id']
            print(f"   Record ID: {self.record_id}")
            return True
        return False

    def test_patient_get_records(self):
        """Test patient getting their records"""
        if not self.patient_token:
            print("❌ Patient token not available")
            return False

        headers = {'Authorization': f'Bearer {self.patient_token}'}
        
        success, response = self.run_test(
            "Patient Get Records",
            "GET",
            "patient/records",
            200,
            headers=headers
        )
        
        if success and isinstance(response, list):
            print(f"   Found {len(response)} records")
            return True
        return False

    def test_patient_generate_access_token(self):
        """Test patient generating access token"""
        if not self.patient_token:
            print("❌ Patient token not available")
            return False

        token_data = {
            "expiry_minutes": 30,
            "doctor_email": "doctor.test@medisync.com"
        }
        
        headers = {'Authorization': f'Bearer {self.patient_token}'}
        
        success, response = self.run_test(
            "Patient Generate Access Token",
            "POST",
            "patient/generate-token",
            200,
            data=token_data,
            headers=headers
        )
        
        if success and 'token' in response:
            self.access_token = response['token']
            print(f"   Access Token: {self.access_token[:20]}...")
            return True
        return False

    def test_doctor_verify_access_token(self):
        """Test doctor verifying access token"""
        if not self.doctor_token or not self.access_token:
            print("❌ Doctor token or access token not available")
            return False

        access_data = {
            "access_token": self.access_token
        }
        
        headers = {'Authorization': f'Bearer {self.doctor_token}'}
        
        success, response = self.run_test(
            "Doctor Verify Access Token",
            "POST",
            "doctor/access",
            200,
            data=access_data,
            headers=headers
        )
        
        return success

    def test_doctor_get_patient_records(self):
        """Test doctor getting patient records with access token"""
        if not self.doctor_token or not self.access_token or not self.patient_id:
            print("❌ Required tokens or patient ID not available")
            return False

        headers = {'Authorization': f'Bearer {self.doctor_token}'}
        
        success, response = self.run_test(
            "Doctor Get Patient Records",
            "GET",
            f"doctor/records/{self.patient_id}?access_token={self.access_token}",
            200,
            headers=headers
        )
        
        if success and isinstance(response, list):
            print(f"   Found {len(response)} records for patient")
            return True
        return False

    def test_patient_emergency_profile(self):
        """Test patient emergency profile with QR code"""
        if not self.patient_token:
            print("❌ Patient token not available")
            return False

        headers = {'Authorization': f'Bearer {self.patient_token}'}
        
        success, response = self.run_test(
            "Patient Emergency Profile",
            "GET",
            "patient/emergency-profile",
            200,
            headers=headers
        )
        
        if success and 'qr_code' in response:
            print(f"   QR Code generated successfully")
            return True
        return False

    def test_patient_access_logs(self):
        """Test patient getting access logs"""
        if not self.patient_token:
            print("❌ Patient token not available")
            return False

        headers = {'Authorization': f'Bearer {self.patient_token}'}
        
        success, response = self.run_test(
            "Patient Access Logs",
            "GET",
            "patient/access-logs",
            200,
            headers=headers
        )
        
        if success and isinstance(response, list):
            print(f"   Found {len(response)} access logs")
            return True
        return False

    def test_invalid_login(self):
        """Test invalid login credentials"""
        login_data = {
            "email": "patient.test@medisync.com",
            "password": "WrongPassword123!"
        }
        
        success, response = self.run_test(
            "Invalid Login Test",
            "POST",
            "auth/login",
            401,
            data=login_data
        )
        
        return success

    def test_duplicate_registration(self):
        """Test duplicate email registration"""
        patient_data = {
            "name": "Jane Doe",
            "email": "patient.test@medisync.com",  # Same email as before
            "password": "Patient456!",
            "role": "patient",
            "blood_group": "A+",
            "allergies": "None",
            "emergency_contact": "+1 987 654 3210"
        }
        
        success, response = self.run_test(
            "Duplicate Registration Test",
            "POST",
            "auth/register",
            400,
            data=patient_data
        )
        
        return success

def main():
    print("🏥 Starting MediSync API Testing...")
    print("=" * 50)
    
    tester = MediSyncAPITester()
    
    # Test sequence
    tests = [
        ("API Health Check", tester.test_health_check),
        ("Patient Registration", tester.test_patient_registration),
        ("Patient Login", tester.test_patient_login),
        ("Hospital Registration", tester.test_hospital_registration),
        ("Doctor Registration", tester.test_doctor_registration),
        ("Hospital Upload Report", tester.test_hospital_upload_report),
        ("Patient Get Records", tester.test_patient_get_records),
        ("Patient Generate Access Token", tester.test_patient_generate_access_token),
        ("Doctor Verify Access Token", tester.test_doctor_verify_access_token),
        ("Doctor Get Patient Records", tester.test_doctor_get_patient_records),
        ("Patient Emergency Profile", tester.test_patient_emergency_profile),
        ("Patient Access Logs", tester.test_patient_access_logs),
        ("Invalid Login Test", tester.test_invalid_login),
        ("Duplicate Registration Test", tester.test_duplicate_registration),
    ]
    
    failed_tests = []
    
    for test_name, test_func in tests:
        try:
            if not test_func():
                failed_tests.append(test_name)
        except Exception as e:
            print(f"❌ {test_name} - Exception: {str(e)}")
            failed_tests.append(test_name)
    
    # Print results
    print("\n" + "=" * 50)
    print(f"📊 Test Results: {tester.tests_passed}/{tester.tests_run} passed")
    
    if failed_tests:
        print(f"\n❌ Failed Tests ({len(failed_tests)}):")
        for test in failed_tests:
            print(f"   - {test}")
    else:
        print("\n✅ All tests passed!")
    
    print("=" * 50)
    return 0 if len(failed_tests) == 0 else 1

if __name__ == "__main__":
    sys.exit(main())