import os
import uuid
import shutil
from datetime import datetime
from typing import List, Optional
from fastapi import APIRouter, HTTPException, Depends, status, UploadFile, File, Form
from backend.models import (
    ComplaintCreate, ComplaintUpdate, ComplaintResponse, ComplaintDetailResponse,
    CommentCreate, CommentResponse
)
from backend.database import get_db_connection, UPLOAD_DIR
from backend.auth import get_current_user, require_roles

router = APIRouter(prefix="/api/complaints", tags=["Complaints"])

@router.post("/upload-image")
async def upload_complaint_image(
    file: UploadFile = File(...),
    current_user: dict = Depends(get_current_user)
):
    # Validate extension
    allowed_extensions = {".png", ".jpg", ".jpeg", ".webp", ".gif"}
    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in allowed_extensions:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file format '{ext}'. Allowed: PNG, JPG, JPEG, WEBP, GIF"
        )
    
    unique_filename = f"{uuid.uuid4().hex}{ext}"
    file_path = UPLOAD_DIR / unique_filename

    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    return {"image_url": f"/uploads/{unique_filename}"}

@router.post("", response_model=ComplaintResponse, status_code=status.HTTP_201_CREATED)
def create_complaint(
    complaint_data: ComplaintCreate,
    current_user: dict = Depends(get_current_user)
):
    conn = get_db_connection()
    cursor = conn.cursor()

    # Validate category exists
    cat = cursor.execute("SELECT category_id FROM categories WHERE category_id = ?", (complaint_data.category_id,)).fetchone()
    if not cat:
        conn.close()
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid category ID")

    now = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
    cursor.execute("""
        INSERT INTO complaints (
            student_id, category_id, title, description, location, priority, status, image_url, created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, 'Submitted', ?, ?, ?)
    """, (
        current_user["user_id"],
        complaint_data.category_id,
        complaint_data.title.strip(),
        complaint_data.description.strip(),
        complaint_data.location.strip(),
        complaint_data.priority,
        complaint_data.image_url,
        now,
        now
    ))
    complaint_id = cursor.lastrowid

    # Add initial creation system comment
    cursor.execute("""
        INSERT INTO complaint_comments (complaint_id, user_id, comment_text, created_at)
        VALUES (?, ?, ?, ?)
    """, (complaint_id, current_user["user_id"], "Complaint submitted and logged into system.", now))

    conn.commit()

    # Fetch created row
    row = cursor.execute("""
        SELECT c.*, 
               u.name as student_name, u.email as student_email,
               a.name as assigned_name, a.department as assigned_department,
               cat.name as category_name, cat.icon as category_icon,
               (SELECT COUNT(*) FROM complaint_comments WHERE complaint_id = c.complaint_id) as comment_count
        FROM complaints c
        JOIN users u ON c.student_id = u.user_id
        LEFT JOIN users a ON c.assigned_to = a.user_id
        JOIN categories cat ON c.category_id = cat.category_id
        WHERE c.complaint_id = ?
    """, (complaint_id,)).fetchone()
    conn.close()

    return dict(row)

@router.get("/my", response_model=List[ComplaintResponse])
def get_my_complaints(
    current_user: dict = Depends(get_current_user)
):
    conn = get_db_connection()
    cursor = conn.cursor()

    if current_user["role"] == "student":
        # Return complaints filed by student
        rows = cursor.execute("""
            SELECT c.*, 
                   u.name as student_name, u.email as student_email,
                   a.name as assigned_name, a.department as assigned_department,
                   cat.name as category_name, cat.icon as category_icon,
                   (SELECT COUNT(*) FROM complaint_comments WHERE complaint_id = c.complaint_id) as comment_count
            FROM complaints c
            JOIN users u ON c.student_id = u.user_id
            LEFT JOIN users a ON c.assigned_to = a.user_id
            JOIN categories cat ON c.category_id = cat.category_id
            WHERE c.student_id = ?
            ORDER BY c.created_at DESC
        """, (current_user["user_id"],)).fetchall()
    elif current_user["role"] == "staff":
        # Return complaints assigned to this staff member
        rows = cursor.execute("""
            SELECT c.*, 
                   u.name as student_name, u.email as student_email,
                   a.name as assigned_name, a.department as assigned_department,
                   cat.name as category_name, cat.icon as category_icon,
                   (SELECT COUNT(*) FROM complaint_comments WHERE complaint_id = c.complaint_id) as comment_count
            FROM complaints c
            JOIN users u ON c.student_id = u.user_id
            LEFT JOIN users a ON c.assigned_to = a.user_id
            JOIN categories cat ON c.category_id = cat.category_id
            WHERE c.assigned_to = ?
            ORDER BY c.created_at DESC
        """, (current_user["user_id"],)).fetchall()
    else: # admin
        rows = cursor.execute("""
            SELECT c.*, 
                   u.name as student_name, u.email as student_email,
                   a.name as assigned_name, a.department as assigned_department,
                   cat.name as category_name, cat.icon as category_icon,
                   (SELECT COUNT(*) FROM complaint_comments WHERE complaint_id = c.complaint_id) as comment_count
            FROM complaints c
            JOIN users u ON c.student_id = u.user_id
            LEFT JOIN users a ON c.assigned_to = a.user_id
            JOIN categories cat ON c.category_id = cat.category_id
            ORDER BY c.created_at DESC
        """).fetchall()

    conn.close()
    return [dict(row) for row in rows]

@router.get("/{complaint_id}", response_model=ComplaintDetailResponse)
def get_complaint_detail(
    complaint_id: int,
    current_user: dict = Depends(get_current_user)
):
    conn = get_db_connection()
    cursor = conn.cursor()

    row = cursor.execute("""
        SELECT c.*, 
               u.name as student_name, u.email as student_email,
               a.name as assigned_name, a.department as assigned_department,
               cat.name as category_name, cat.icon as category_icon,
               (SELECT COUNT(*) FROM complaint_comments WHERE complaint_id = c.complaint_id) as comment_count
        FROM complaints c
        JOIN users u ON c.student_id = u.user_id
        LEFT JOIN users a ON c.assigned_to = a.user_id
        JOIN categories cat ON c.category_id = cat.category_id
        WHERE c.complaint_id = ?
    """, (complaint_id,)).fetchone()

    if not row:
        conn.close()
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Complaint not found")

    # If student, verify they own the complaint or if admin/staff allow view
    if current_user["role"] == "student" and row["student_id"] != current_user["user_id"]:
        conn.close()
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied to this complaint")

    # Fetch comments
    comment_rows = cursor.execute("""
        SELECT cc.comment_id, cc.complaint_id, cc.user_id, cc.comment_text, cc.created_at,
               u.name as user_name, u.role as user_role
        FROM complaint_comments cc
        JOIN users u ON cc.user_id = u.user_id
        WHERE cc.complaint_id = ?
        ORDER BY cc.created_at ASC
    """, (complaint_id,)).fetchall()

    conn.close()

    result = dict(row)
    result["comments"] = [dict(c) for c in comment_rows]
    return result

@router.post("/{complaint_id}/comments", response_model=CommentResponse, status_code=status.HTTP_201_CREATED)
def add_comment(
    complaint_id: int,
    comment_data: CommentCreate,
    current_user: dict = Depends(get_current_user)
):
    conn = get_db_connection()
    cursor = conn.cursor()

    # Check complaint exists
    complaint = cursor.execute("SELECT * FROM complaints WHERE complaint_id = ?", (complaint_id,)).fetchone()
    if not complaint:
        conn.close()
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Complaint not found")

    # Permission check: student must own it; staff/admin can comment
    if current_user["role"] == "student" and complaint["student_id"] != current_user["user_id"]:
        conn.close()
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cannot comment on another student's complaint")

    now = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
    cursor.execute("""
        INSERT INTO complaint_comments (complaint_id, user_id, comment_text, created_at)
        VALUES (?, ?, ?, ?)
    """, (complaint_id, current_user["user_id"], comment_data.comment_text.strip(), now))
    comment_id = cursor.lastrowid

    # Update complaint timestamp
    cursor.execute("UPDATE complaints SET updated_at = ? WHERE complaint_id = ?", (now, complaint_id))
    conn.commit()

    conn.close()

    return {
        "comment_id": comment_id,
        "complaint_id": complaint_id,
        "user_id": current_user["user_id"],
        "user_name": current_user["name"],
        "user_role": current_user["role"],
        "comment_text": comment_data.comment_text.strip(),
        "created_at": now
    }

@router.patch("/{complaint_id}", response_model=ComplaintResponse)
def update_complaint_by_student(
    complaint_id: int,
    update_data: ComplaintUpdate,
    current_user: dict = Depends(get_current_user)
):
    conn = get_db_connection()
    cursor = conn.cursor()

    complaint = cursor.execute("SELECT * FROM complaints WHERE complaint_id = ?", (complaint_id,)).fetchone()
    if not complaint:
        conn.close()
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Complaint not found")

    # Check permissions: only student owner or admin can edit details
    if current_user["role"] == "student" and complaint["student_id"] != current_user["user_id"]:
        conn.close()
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cannot edit another student's complaint")

    # If student, can only edit if status is 'Submitted'
    if current_user["role"] == "student" and complaint["status"] != "Submitted":
        conn.close()
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Complaints can only be edited while in 'Submitted' status")

    updates = []
    params = []
    if update_data.title is not None:
        updates.append("title = ?")
        params.append(update_data.title.strip())
    if update_data.description is not None:
        updates.append("description = ?")
        params.append(update_data.description.strip())
    if update_data.location is not None:
        updates.append("location = ?")
        params.append(update_data.location.strip())
    if update_data.category_id is not None:
        updates.append("category_id = ?")
        params.append(update_data.category_id)
    if update_data.priority is not None:
        updates.append("priority = ?")
        params.append(update_data.priority)

    if not updates:
        conn.close()
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No fields provided for update")

    now = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
    updates.append("updated_at = ?")
    params.append(now)

    params.append(complaint_id)
    sql = f"UPDATE complaints SET {', '.join(updates)} WHERE complaint_id = ?"
    cursor.execute(sql, params)
    conn.commit()

    row = cursor.execute("""
        SELECT c.*, 
               u.name as student_name, u.email as student_email,
               a.name as assigned_name, a.department as assigned_department,
               cat.name as category_name, cat.icon as category_icon,
               (SELECT COUNT(*) FROM complaint_comments WHERE complaint_id = c.complaint_id) as comment_count
        FROM complaints c
        JOIN users u ON c.student_id = u.user_id
        LEFT JOIN users a ON c.assigned_to = a.user_id
        JOIN categories cat ON c.category_id = cat.category_id
        WHERE c.complaint_id = ?
    """, (complaint_id,)).fetchone()
    conn.close()

    return dict(row)

@router.delete("/{complaint_id}")
def delete_complaint(
    complaint_id: int,
    current_user: dict = Depends(get_current_user)
):
    conn = get_db_connection()
    cursor = conn.cursor()

    complaint = cursor.execute("SELECT * FROM complaints WHERE complaint_id = ?", (complaint_id,)).fetchone()
    if not complaint:
        conn.close()
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Complaint not found")

    if current_user["role"] == "student":
        if complaint["student_id"] != current_user["user_id"]:
            conn.close()
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cannot delete another user's complaint")
        if complaint["status"] != "Submitted":
            conn.close()
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Complaints can only be deleted while in 'Submitted' status")

    cursor.execute("DELETE FROM complaints WHERE complaint_id = ?", (complaint_id,))
    conn.commit()
    conn.close()

    return {"message": "Complaint successfully deleted", "complaint_id": complaint_id}
