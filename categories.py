from fastapi import APIRouter
from typing import List
from backend.models import CategoryResponse
from backend.database import get_db_connection

router = APIRouter(prefix="/api/categories", tags=["Categories"])

@router.get("", response_model=List[CategoryResponse])
def get_categories():
    conn = get_db_connection()
    rows = conn.execute("SELECT category_id, name, description, icon FROM categories ORDER BY category_id ASC").fetchall()
    conn.close()
    return [dict(row) for row in rows]
