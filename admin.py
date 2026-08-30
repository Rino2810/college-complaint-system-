from fastapi import APIRouter, HTTPException, Depends, status, Query
from typing import List, Optional
from datetime import datetime
from backend.models import (
    ComplaintResponse, ComplaintAssign, ComplaintStatusUpdate, AdminStatsResponse, UserResponse
)
from backend.database import get_db_connection
from backend.auth import get_current_user, require_roles

router = APIRouter(prefix="/api/admin", tags=["Admin & Staff Management"])

@router.get("/staff", response_model=List[UserResponse])
def get_staff_members(
    current_user: dict = Depends(require_roles(["admin", "staff"]))
):
    conn = get_db_connection()
    rows = conn.execute("""
        SELECT user_id, name, email, role, department, created_at
        FROM users
        WHERE role = 'staff'
        ORDER BY department ASC, name ASC
    """).fetchall()
    conn.close()
    return [dict(row) for row in rows]

@router.get("/complaints", response_model=List[ComplaintResponse])
def list_admin_complaints(
    status: Optional[str] = Query(None),
    category_id: Optional[int] = Query(None),
    priority: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    assigned_to: Optional[int] = Query(None),
    current_user: dict = Depends(require_roles(["admin", "staff"]))
):
    conn = get_db_connection()
    cursor = conn.cursor()

    query = """
        SELECT c.*, 
               u.name as student_name, u.email as student_email,
               a.name as assigned_name, a.department as assigned_department,
               cat.name as category_name, cat.icon as category_icon,
               (SELECT COUNT(*) FROM complaint_comments WHERE complaint_id = c.complaint_id) as comment_count
        FROM complaints c
        JOIN users u ON c.student_id = u.user_id
        LEFT JOIN users a ON c.assigned_to = a.user_id
        JOIN categories cat ON c.category_id = cat.category_id
        WHERE 1=1
    """
    params = []

    # If staff (and not admin), they can see all or filter their department/assigned
    if status:
        query += " AND c.status = ?"
        params.append(status)
    if category_id:
        query += " AND c.category_id = ?"
        params.append(category_id)
    if priority:
        query += " AND c.priority = ?"
        params.append(priority)
    if assigned_to:
        query += " AND c.assigned_to = ?"
        params.append(assigned_to)
    if search:
        query += " AND (c.title LIKE ? OR c.description LIKE ? OR c.location LIKE ? OR u.name LIKE ?)"
        term = f"%{search.strip()}%"
        params.extend([term, term, term, term])

    query += " ORDER BY c.created_at DESC"

    rows = cursor.execute(query, params).fetchall()
    conn.close()
    return [dict(row) for row in rows]

@router.patch("/complaints/{complaint_id}/assign", response_model=ComplaintResponse)
def assign_complaint(
    complaint_id: int,
    assign_data: ComplaintAssign,
    current_user: dict = Depends(require_roles(["admin"]))
):
    conn = get_db_connection()
    cursor = conn.cursor()

    complaint = cursor.execute("SELECT * FROM complaints WHERE complaint_id = ?", (complaint_id,)).fetchone()
    if not complaint:
        conn.close()
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Complaint not found")

    staff_name = "Unassigned"
    if assign_data.assigned_to:
        staff = cursor.execute("SELECT name, role FROM users WHERE user_id = ?", (assign_data.assigned_to,)).fetchone()
        if not staff or staff["role"] != "staff":
            conn.close()
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Selected user is not a valid staff member")
        staff_name = staff["name"]

    now = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
    # Auto-update status to 'Assigned' if it was 'Submitted' or 'Under Review'
    new_status = complaint["status"]
    if assign_data.assigned_to and complaint["status"] in ("Submitted", "Under Review"):
        new_status = "Assigned"

    cursor.execute("""
        UPDATE complaints 
        SET assigned_to = ?, status = ?, updated_at = ? 
        WHERE complaint_id = ?
    """, (assign_data.assigned_to, new_status, now, complaint_id))

    # Add audit comment
    cursor.execute("""
        INSERT INTO complaint_comments (complaint_id, user_id, comment_text, created_at)
        VALUES (?, ?, ?, ?)
    """, (complaint_id, current_user["user_id"], f"Ticket assigned to {staff_name} by Admin {current_user['name']}.", now))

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

@router.patch("/complaints/{complaint_id}/status", response_model=ComplaintResponse)
def update_complaint_status(
    complaint_id: int,
    status_data: ComplaintStatusUpdate,
    current_user: dict = Depends(get_current_user)
):
    conn = get_db_connection()
    cursor = conn.cursor()

    complaint = cursor.execute("SELECT * FROM complaints WHERE complaint_id = ?", (complaint_id,)).fetchone()
    if not complaint:
        conn.close()
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Complaint not found")

    # Workflow validation rules based on role and spec status workflow matrix
    # Allowed statuses: Submitted -> Under Review -> Assigned -> In Progress -> Resolved -> Closed
    user_role = current_user["role"]

    if user_role == "student":
        # Student can only move Resolved -> Closed, or delete if Submitted
        if status_data.status != "Closed" or complaint["status"] != "Resolved":
            conn.close()
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN, 
                detail="Students can only transition complaints from 'Resolved' to 'Closed' upon validating the fix."
            )
    elif user_role == "staff":
        # Staff can update tickets assigned to them to In Progress or Resolved
        if complaint["assigned_to"] != current_user["user_id"] and current_user["role"] != "admin":
            conn.close()
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You can only update complaints assigned to you."
            )
        if status_data.status not in ("In Progress", "Resolved", "Under Review"):
            conn.close()
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Staff can transition status to 'Under Review', 'In Progress', or 'Resolved'."
            )
    # Admin can change to any valid status

    now = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
    resolution_notes = status_data.resolution_notes or complaint["resolution_notes"]

    cursor.execute("""
        UPDATE complaints 
        SET status = ?, resolution_notes = ?, updated_at = ? 
        WHERE complaint_id = ?
    """, (status_data.status, resolution_notes, now, complaint_id))

    # Add timeline comment
    note_msg = f" Status changed to [{status_data.status}] by {current_user['name']} ({user_role.capitalize()})."
    if status_data.resolution_notes:
        note_msg += f"\nResolution Details: {status_data.resolution_notes}"

    cursor.execute("""
        INSERT INTO complaint_comments (complaint_id, user_id, comment_text, created_at)
        VALUES (?, ?, ?, ?)
    """, (complaint_id, current_user["user_id"], note_msg, now))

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

@router.get("/stats", response_model=AdminStatsResponse)
def get_admin_stats(
    current_user: dict = Depends(require_roles(["admin", "staff"]))
):
    conn = get_db_connection()
    cursor = conn.cursor()

    total = cursor.execute("SELECT COUNT(*) as c FROM complaints").fetchone()["c"]
    submitted = cursor.execute("SELECT COUNT(*) as c FROM complaints WHERE status = 'Submitted'").fetchone()["c"]
    under_review = cursor.execute("SELECT COUNT(*) as c FROM complaints WHERE status = 'Under Review'").fetchone()["c"]
    assigned = cursor.execute("SELECT COUNT(*) as c FROM complaints WHERE status = 'Assigned'").fetchone()["c"]
    in_progress = cursor.execute("SELECT COUNT(*) as c FROM complaints WHERE status = 'In Progress'").fetchone()["c"]
    resolved = cursor.execute("SELECT COUNT(*) as c FROM complaints WHERE status = 'Resolved'").fetchone()["c"]
    closed = cursor.execute("SELECT COUNT(*) as c FROM complaints WHERE status = 'Closed'").fetchone()["c"]

    urgent = cursor.execute("SELECT COUNT(*) as c FROM complaints WHERE priority = 'Urgent' AND status NOT IN ('Resolved', 'Closed')").fetchone()["c"]
    high = cursor.execute("SELECT COUNT(*) as c FROM complaints WHERE priority = 'High' AND status NOT IN ('Resolved', 'Closed')").fetchone()["c"]

    # Category breakdown
    cat_rows = cursor.execute("""
        SELECT cat.name, cat.icon, COUNT(c.complaint_id) as count
        FROM categories cat
        LEFT JOIN complaints c ON cat.category_id = c.category_id
        GROUP BY cat.category_id, cat.name, cat.icon
        ORDER BY count DESC
    """).fetchall()

    # Recent activity
    recent_rows = cursor.execute("""
        SELECT cc.comment_id, cc.complaint_id, cc.comment_text, cc.created_at,
               u.name as user_name, u.role as user_role,
               c.title as complaint_title
        FROM complaint_comments cc
        JOIN users u ON cc.user_id = u.user_id
        JOIN complaints c ON cc.complaint_id = c.complaint_id
        ORDER BY cc.created_at DESC
        LIMIT 6
    """).fetchall()

    conn.close()

    return {
        "total_complaints": total,
        "submitted_count": submitted,
        "under_review_count": under_review,
        "assigned_count": assigned,
        "in_progress_count": in_progress,
        "resolved_count": resolved,
        "closed_count": closed,
        "urgent_priority_count": urgent,
        "high_priority_count": high,
        "categories_breakdown": [dict(r) for r in cat_rows],
        "recent_activity": [dict(r) for r in recent_rows]
    }
