import os
import sys
import unittest
from fastapi.testclient import TestClient

# Add project root to sys.path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from backend.main import app
from backend.database import init_db

class TestCollegeComplaintSystem(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        init_db()
        cls.client = TestClient(app)

    def test_01_categories(self):
        res = self.client.get("/api/categories")
        self.assertEqual(res.status_code, 200)
        categories = res.json()
        self.assertTrue(len(categories) >= 5)
        print("[OK] Categories endpoint verified")

    def test_02_auth_student_login(self):
        res = self.client.post("/api/auth/login", json={
            "email": "alex.student@campus.edu",
            "password": "password123"
        })
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertIn("access_token", data)
        self.assertEqual(data["user"]["role"], "student")
        print("[OK] Student auth verified")

    def test_03_auth_admin_login(self):
        res = self.client.post("/api/auth/login", json={
            "email": "admin@campus.edu",
            "password": "password123"
        })
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertIn("access_token", data)
        self.assertEqual(data["user"]["role"], "admin")
        print("[OK] Admin auth verified")

    def test_04_create_complaint_and_workflow(self):
        # 1. Login as Student
        student_res = self.client.post("/api/auth/login", json={
            "email": "alex.student@campus.edu",
            "password": "password123"
        }).json()
        student_token = student_res["access_token"]
        student_headers = {"Authorization": f"Bearer {student_token}"}

        # 2. File Complaint
        new_comp = self.client.post("/api/complaints", json={
            "title": "Air Conditioner Leaking in CS Lab 2",
            "description": "The ceiling mounted split AC unit has continuous water dripping onto desk 4.",
            "location": "CS Building - Lab 2",
            "category_id": 1,
            "priority": "High"
        }, headers=student_headers)
        self.assertEqual(new_comp.status_code, 201)
        comp_data = new_comp.json()
        complaint_id = comp_data["complaint_id"]
        self.assertEqual(comp_data["status"], "Submitted")
        print(f"[OK] Complaint created: ID #{complaint_id} with status 'Submitted'")

        # 3. Login as Admin & Assign to Staff
        admin_res = self.client.post("/api/auth/login", json={
            "email": "admin@campus.edu",
            "password": "password123"
        }).json()
        admin_token = admin_res["access_token"]
        admin_headers = {"Authorization": f"Bearer {admin_token}"}

        assign_res = self.client.patch(f"/api/admin/complaints/{complaint_id}/assign", json={
            "assigned_to": 3 # Eng. Sarah Jenkins (Hostel & Infra Staff)
        }, headers=admin_headers)
        self.assertEqual(assign_res.status_code, 200)
        self.assertEqual(assign_res.json()["status"], "Assigned")
        print(f"[OK] Complaint #{complaint_id} assigned to staff (Status -> 'Assigned')")

        # 4. Login as Staff & update to 'In Progress'
        staff_res = self.client.post("/api/auth/login", json={
            "email": "sarah.j@campus.edu",
            "password": "password123"
        }).json()
        staff_token = staff_res["access_token"]
        staff_headers = {"Authorization": f"Bearer {staff_token}"}

        progress_res = self.client.patch(f"/api/admin/complaints/{complaint_id}/status", json={
            "status": "In Progress"
        }, headers=staff_headers)
        self.assertEqual(progress_res.status_code, 200)
        self.assertEqual(progress_res.json()["status"], "In Progress")
        print(f"[OK] Staff marked complaint #{complaint_id} 'In Progress'")

        # 5. Staff posts resolution fix
        resolve_res = self.client.patch(f"/api/admin/complaints/{complaint_id}/status", json={
            "status": "Resolved",
            "resolution_notes": "Cleaned the drain pipe blockage and resealed evaporator tray."
        }, headers=staff_headers)
        self.assertEqual(resolve_res.status_code, 200)
        self.assertEqual(resolve_res.json()["status"], "Resolved")
        print(f"[OK] Staff marked complaint #{complaint_id} 'Resolved'")

        # 6. Student adds comment & validates closure
        comment_res = self.client.post(f"/api/complaints/{complaint_id}/comments", json={
            "comment_text": "Verified today, no more water dripping. Thank you!"
        }, headers=student_headers)
        self.assertEqual(comment_res.status_code, 201)

        close_res = self.client.patch(f"/api/admin/complaints/{complaint_id}/status", json={
            "status": "Closed"
        }, headers=student_headers)
        self.assertEqual(close_res.status_code, 200)
        self.assertEqual(close_res.json()["status"], "Closed")
        print(f"[OK] Student validated and closed complaint #{complaint_id} (Status -> 'Closed')")

    def test_05_admin_stats(self):
        admin_res = self.client.post("/api/auth/login", json={
            "email": "admin@campus.edu",
            "password": "password123"
        }).json()
        admin_headers = {"Authorization": f"Bearer {admin_res['access_token']}"}

        stats_res = self.client.get("/api/admin/stats", headers=admin_headers)
        self.assertEqual(stats_res.status_code, 200)
        stats = stats_res.json()
        self.assertIn("total_complaints", stats)
        self.assertIn("categories_breakdown", stats)
        self.assertIn("recent_activity", stats)
        print(f"[OK] Admin stats verified: Total complaints = {stats['total_complaints']}")


if __name__ == "__main__":
    unittest.main()
