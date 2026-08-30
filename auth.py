from fastapi import APIRouter, HTTPException, Depends, status
from backend.models import UserRegister, UserLogin, UserResponse, TokenResponse
from backend.database import get_db_connection
from backend.auth import get_password_hash, verify_password, create_access_token, get_current_user
import sqlite3

router = APIRouter(prefix="/api/auth", tags=["Authentication"])

@router.post("/register", response_model=TokenResponse)
def register(user_data: UserRegister):
    conn = get_db_connection()
    cursor = conn.cursor()

    # Check if user already exists
    cursor.execute("SELECT user_id FROM users WHERE LOWER(email) = LOWER(?)", (user_data.email.strip(),))
    if cursor.fetchone():
        conn.close()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A user with this email address already exists."
        )

    hashed_pw = get_password_hash(user_data.password)
    cursor.execute(
        "INSERT INTO users (name, email, password_hash, role, department) VALUES (?, ?, ?, ?, ?)",
        (user_data.name.strip(), user_data.email.strip().lower(), hashed_pw, user_data.role, user_data.department)
    )
    user_id = cursor.lastrowid
    conn.commit()

    user_row = cursor.execute("SELECT user_id, name, email, role, department, created_at FROM users WHERE user_id = ?", (user_id,)).fetchone()
    conn.close()

    user_dict = dict(user_row)
    token = create_access_token(data={"sub": user_id, "role": user_dict["role"]})

    return {
        "access_token": token,
        "token_type": "bearer",
        "user": user_dict
    }

@router.post("/login", response_model=TokenResponse)
def login(login_data: UserLogin):
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute(
        "SELECT user_id, name, email, password_hash, role, department, created_at FROM users WHERE LOWER(email) = LOWER(?)",
        (login_data.email.strip(),)
    )
    user = cursor.fetchone()
    conn.close()

    if not user or not verify_password(login_data.password, user["password_hash"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password. Please check your credentials."
        )

    user_dict = {
        "user_id": user["user_id"],
        "name": user["name"],
        "email": user["email"],
        "role": user["role"],
        "department": user["department"],
        "created_at": user["created_at"]
    }
    token = create_access_token(data={"sub": user["user_id"], "role": user["role"]})

    return {
        "access_token": token,
        "token_type": "bearer",
        "user": user_dict
    }

@router.get("/me", response_model=UserResponse)
def get_me(current_user: dict = Depends(get_current_user)):
    return current_user
