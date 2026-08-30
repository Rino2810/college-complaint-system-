from pydantic import BaseModel, EmailStr, Field
from typing import Optional, List
from datetime import datetime

# --- Auth Models ---
EMAIL_PATTERN = r"^[\w\.-]+@[\w\.-]+\.\w+$"

class UserRegister(BaseModel):
    name: str = Field(..., min_length=2, max_length=100)
    email: str = Field(..., pattern=EMAIL_PATTERN)
    password: str = Field(..., min_length=6)
    role: str = Field(default="student", pattern="^(student|staff|admin)$")
    department: Optional[str] = None

class UserLogin(BaseModel):
    email: str = Field(..., pattern=EMAIL_PATTERN)
    password: str


class UserResponse(BaseModel):
    user_id: int
    name: str
    email: str
    role: str
    department: Optional[str] = None
    created_at: Optional[str] = None

class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse

# --- Category Models ---
class CategoryResponse(BaseModel):
    category_id: int
    name: str
    description: Optional[str] = None
    icon: Optional[str] = None

# --- Comment Models ---
class CommentCreate(BaseModel):
    comment_text: str = Field(..., min_length=1, max_length=2000)

class CommentResponse(BaseModel):
    comment_id: int
    complaint_id: int
    user_id: int
    user_name: str
    user_role: str
    comment_text: str
    created_at: str

# --- Complaint Models ---
class ComplaintCreate(BaseModel):
    title: str = Field(..., min_length=5, max_length=150)
    description: str = Field(..., min_length=10, max_length=5000)
    location: str = Field(..., min_length=2, max_length=100)
    category_id: int
    priority: str = Field(default="Medium", pattern="^(Low|Medium|High|Urgent)$")
    image_url: Optional[str] = None

class ComplaintUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=5, max_length=150)
    description: Optional[str] = Field(None, min_length=10, max_length=5000)
    location: Optional[str] = Field(None, min_length=2, max_length=100)
    category_id: Optional[int] = None
    priority: Optional[str] = Field(None, pattern="^(Low|Medium|High|Urgent)$")

class ComplaintAssign(BaseModel):
    assigned_to: Optional[int] = None # staff user_id or None to unassign

class ComplaintStatusUpdate(BaseModel):
    status: str = Field(..., pattern="^(Submitted|Under Review|Assigned|In Progress|Resolved|Closed)$")
    resolution_notes: Optional[str] = None

class ComplaintResponse(BaseModel):
    complaint_id: int
    student_id: int
    student_name: str
    student_email: str
    assigned_to: Optional[int] = None
    assigned_name: Optional[str] = None
    assigned_department: Optional[str] = None
    category_id: int
    category_name: str
    category_icon: Optional[str] = None
    title: str
    description: str
    location: str
    priority: str
    status: str
    image_url: Optional[str] = None
    resolution_notes: Optional[str] = None
    comment_count: int = 0
    created_at: str
    updated_at: str

class ComplaintDetailResponse(ComplaintResponse):
    comments: List[CommentResponse] = []

# --- Admin Stats ---
class AdminStatsResponse(BaseModel):
    total_complaints: int
    submitted_count: int
    under_review_count: int
    assigned_count: int
    in_progress_count: int
    resolved_count: int
    closed_count: int
    urgent_priority_count: int
    high_priority_count: int
    categories_breakdown: List[dict]
    recent_activity: List[dict]
