import uvicorn
import os
import sys

# Ensure backend package can be imported directly
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

if __name__ == "__main__":
    print("\n========================================================")
    print(" [CAMPUSCARE] College Complaint Management System")
    print("========================================================")
    print(" Server URL:       http://127.0.0.1:8000")
    print(" Interactive Docs: http://127.0.0.1:8000/docs")
    print("\n Demo Accounts (Password: password123):")
    print(" - Student:      alex.student@campus.edu")
    print(" - IT Staff:     dr.vance@campus.edu")
    print(" - Infra Staff:  sarah.j@campus.edu")
    print(" - Admin:        admin@campus.edu")
    print("========================================================\n")
    
    uvicorn.run("backend.main:app", host="127.0.0.1", port=8000, reload=False)

