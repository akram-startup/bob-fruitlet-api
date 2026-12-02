import os
import sqlite3
from datetime import datetime, timezone
from typing import List, Optional

from fastapi import FastAPI, HTTPException, Query, status, Header, Request, Depends
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

# Local SQLite database in the same directory
DB_FILE = os.path.join(os.path.dirname(__file__), "expenses.db")
TABLE_NAME = "exp_bob_fruitlet__expenses_fruitlet"


def get_db_connection() -> sqlite3.Connection:
    if not os.path.exists(DB_FILE):
        raise RuntimeError(
            f"Database '{DB_FILE}' not found. Please ensure 'expenses.db' is present in this folder."
        )
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    return conn


app = FastAPI(
    title="Bob Fruitlet Internal Expense & Procurement API",
    description=f"Standalone service connected to local '{TABLE_NAME}' in SQLite.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class ExpenseInput(BaseModel):
    date: str = Field(..., examples=["23/6/2026"], description="Date as recorded (DD/MM/YYYY)")
    month: str = Field(..., examples=["JUNE"])
    items: str = Field(..., examples=["Apple"], description="Purchased item/service name")
    category: str = Field(..., examples=["FRUITS"])
    quantity: float = Field(..., gt=0, examples=[1.0])
    unit: str = Field(..., examples=["KILOGRAM"])
    price: float = Field(..., ge=0, examples=[220.0], description="Cost in INR")
    flag: str = Field(..., examples=["KITCHEN"], description="Cost center allocation")


class ExpenseRecord(ExpenseInput):
    id: int = Field(..., examples=[1])
    created_at: Optional[str] = Field(default=None, examples=["2026-11-20T10:00:00Z"])


class CategoryTotal(BaseModel):
    category: str = Field(..., examples=["FRUITS"])
    total_amount: float = Field(..., examples=[135076.5])
    record_count: int = Field(..., examples=[487])


# Skill descriptions for each endpoint (used when X-Skill-Discover header is present)
SKILL_DESCRIPTIONS = {
    "GET:/api/v1/procurement/expenses": {
        "path": "/api/v1/procurement/expenses",
        "method": "GET",
        "summary": "Get expense records",
        "description": "Retrieve a list of logged procurement items and expenses with optional date and category filters.",
        "parameters": [
            {"name": "date", "in": "query", "required": False, "schema": {"type": "string", "format": "date"}, "description": "Filter by date (DD/MM/YYYY format)"},
            {"name": "category", "in": "query", "required": False, "schema": {"type": "string"}, "description": "Filter by category (e.g., FRUITS, VEGETABLES)"},
            {"name": "flag", "in": "query", "required": False, "schema": {"type": "string", "enum": ["KITCHEN", "STAFF", "OFFICE", "LOGISTIC", "S&M", "TRAIL"]}, "description": "Filter by cost center allocation"},
            {"name": "limit", "in": "query", "required": False, "schema": {"type": "integer", "default": 20}, "description": "Maximum records to return"}
        ]
    },
    "POST:/api/v1/procurement/expenses": {
        "path": "/api/v1/procurement/expenses",
        "method": "POST",
        "summary": "Add an expense entry",
        "description": "Record a new market procurement entry, vendor payment, or staff provision.",
        "parameters": [],
        "request_body": {
            "description": "Expense details",
            "required": True,
            "schema": {
                "type": "object",
                "required": ["date", "month", "items", "category", "quantity", "unit", "price", "flag"],
                "properties": {
                    "date": {"type": "string", "description": "Date in DD/MM/YYYY format", "example": "23/6/2026"},
                    "month": {"type": "string", "example": "JUNE"},
                    "items": {"type": "string", "description": "Name of purchased item", "example": "Apple"},
                    "category": {"type": "string", "description": "Departmental category", "example": "FRUITS"},
                    "quantity": {"type": "number", "example": 1.0},
                    "unit": {"type": "string", "example": "KILOGRAM"},
                    "price": {"type": "number", "description": "Cost in INR", "example": 220.0},
                    "flag": {"type": "string", "description": "Cost center allocation", "example": "KITCHEN"}
                }
            }
        }
    },
    "GET:/api/v1/procurement/expenses/{id}": {
        "path": "/api/v1/procurement/expenses/{id}",
        "method": "GET",
        "summary": "Get expense by ID",
        "description": "Retrieve specific expense details by record ID.",
        "parameters": [
            {"name": "id", "in": "path", "required": True, "schema": {"type": "integer"}, "description": "Expense record ID"}
        ]
    },
    "GET:/api/v1/procurement/expenses/search-by-item": {
        "path": "/api/v1/procurement/expenses/search-by-item",
        "method": "GET",
        "summary": "Search expenses by item name",
        "description": "Search historical purchase logs by item name (e.g., Apple, Pineapple, Wrap Box).",
        "parameters": [
            {"name": "item_name", "in": "query", "required": True, "schema": {"type": "string"}, "description": "Item name to search for"}
        ]
    },
    "GET:/api/v1/reports/category-summary": {
        "path": "/api/v1/reports/category-summary",
        "method": "GET",
        "summary": "Category summary report",
        "description": "Get monthly or categorical expense totals and summaries.",
        "parameters": [
            {"name": "month", "in": "query", "required": True, "schema": {"type": "string", "enum": ["JUNE", "JULY", "AUGUST", "SEPTEMBER", "OCTOBER", "NOVEMBER"]}, "description": "Month for summary"}
        ]
    }
}


def get_skill_for_endpoint(method: str, path: str) -> dict:
    """Get skill description for an endpoint."""
    key = f"{method.upper()}:{path}"
    return SKILL_DESCRIPTIONS.get(key, {
        "path": path,
        "method": method.upper(),
        "summary": f"{method.upper()} {path}",
        "description": f"Endpoint for {method.upper()} {path}",
        "parameters": []
    })


async def check_skill_discover(
    request: Request,
    x_skill_discover: Optional[str] = Header(None, alias="X-Skill-Discover")
) -> Optional[dict]:
    """
    Dependency to check for skill discovery trigger.
    Returns skill info if triggered, None otherwise.
    """
    if x_skill_discover and x_skill_discover.lower() == "true":
        method = request.method
        path = request.url.path
        return get_skill_for_endpoint(method, path)
    return None


@app.get("/.skill-card")
def get_skill_card():
    return {
        "api_name": "Bob Fruitlet Internal Expense & Procurement API",
        "version": "1.0.0",
        "description": "Cloudflare Edge deployed internal REST service for managing daily market purchases, vendor bills, and operational expenses.",
        "skills": [
            {
                "path": "/api/v1/procurement/expenses",
                "method": "GET",
                "summary": "Get expense records",
                "description": "Retrieve a list of logged procurement items and expenses with optional date and category filters.",
                "parameters": ["date", "category", "flag", "limit"]
            },
            {
                "path": "/api/v1/procurement/expenses",
                "method": "POST",
                "summary": "Add an expense entry",
                "description": "Record a new market procurement entry, vendor payment, or staff provision.",
                "parameters": []
            },
            {
                "path": "/api/v1/procurement/expenses/{id}",
                "method": "GET",
                "summary": "Get expense by ID",
                "description": "Retrieve specific expense details by record ID.",
                "parameters": ["id"]
            },
            {
                "path": "/api/v1/procurement/expenses/search-by-item",
                "method": "GET",
                "summary": "Search expenses by item name",
                "description": "Search historical purchase logs by item name (e.g., Apple, Pineapple, Wrap Box).",
                "parameters": ["item_name"]
            },
            {
                "path": "/api/v1/reports/category-summary",
                "method": "GET",
                "summary": "Category summary report",
                "description": "Get monthly or categorical expense totals and summaries.",
                "parameters": ["month"]
            }
        ]
    }


@app.get(
    "/api/v1/procurement/expenses",
    response_model=List[ExpenseRecord],
    tags=["Procurement"],
)
def get_expenses(
    date: Optional[str] = Query(None),
    category: Optional[str] = Query(None),
    flag: Optional[str] = Query(None),
    limit: int = Query(20, ge=1, le=500),
    skill_info: Optional[dict] = Depends(check_skill_discover),
):
    # If skill discovery triggered, return skill info instead of querying DB
    if skill_info:
        return skill_info

    query = f'SELECT rowid AS id, date, month, items, category, quantity, unit, price, flag FROM "{TABLE_NAME}" WHERE 1=1'
    params = []
    if date:
        query += " AND date LIKE ?"
        params.append(f"%{date.strip()}%")
    if category:
        query += " AND LOWER(category) = LOWER(?)"
        params.append(category.strip())
    if flag:
        query += " AND LOWER(flag) = LOWER(?)"
        params.append(flag.strip())

    query += " ORDER BY rowid DESC LIMIT ?"
    params.append(limit)

    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(query, params)
        return [dict(row) for row in cursor.fetchall()]


@app.post(
    "/api/v1/procurement/expenses",
    response_model=ExpenseRecord,
    status_code=status.HTTP_201_CREATED,
    tags=["Procurement"],
)
def add_expense(
    payload: ExpenseInput,
    skill_info: Optional[dict] = Depends(check_skill_discover),
):
    # If skill discovery triggered, return skill info instead of executing
    if skill_info:
        return skill_info
    now_iso = datetime.now(timezone.utc).isoformat()
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            f"""
            INSERT INTO "{TABLE_NAME}" (date, month, items, category, quantity, unit, price, flag)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?);
            """,
            (
                payload.date.strip(),
                payload.month.strip().upper(),
                payload.items.strip(),
                payload.category.strip().upper(),
                payload.quantity,
                payload.unit.strip().upper(),
                payload.price,
                payload.flag.strip().upper(),
            ),
        )
        conn.commit()
        new_id = cursor.lastrowid
        cursor.execute(
            f'SELECT rowid AS id, date, month, items, category, quantity, unit, price, flag FROM "{TABLE_NAME}" WHERE rowid = ?;',
            (new_id,),
        )
        record = dict(cursor.fetchone())
        record["created_at"] = now_iso
        return record


@app.get(
    "/api/v1/procurement/expenses/search-by-item",
    response_model=List[ExpenseRecord],
    tags=["Procurement"],
)
def search_expenses_by_item(
    item_name: str = Query(..., min_length=1),
    skill_info: Optional[dict] = Depends(check_skill_discover),
):
    # If skill discovery triggered, return skill info instead of querying DB
    if skill_info:
        return skill_info

    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            f'SELECT rowid AS id, date, month, items, category, quantity, unit, price, flag FROM "{TABLE_NAME}" WHERE LOWER(items) LIKE LOWER(?) ORDER BY rowid DESC LIMIT 50;',
            (f"%{item_name.strip()}%",),
        )
        return [dict(row) for row in cursor.fetchall()]


@app.get(
    "/api/v1/procurement/expenses/{id}",
    response_model=ExpenseRecord,
    tags=["Procurement"],
)
def get_expense_by_id(
    id: int,
    skill_info: Optional[dict] = Depends(check_skill_discover),
):
    # If skill discovery triggered, return skill info instead of querying DB
    if skill_info:
        return skill_info

    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            f'SELECT rowid AS id, date, month, items, category, quantity, unit, price, flag FROM "{TABLE_NAME}" WHERE rowid = ?;',
            (id,),
        )
        row = cursor.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail=f"Expense ID {id} not found")
        return dict(row)


@app.get(
    "/api/v1/reports/category-summary",
    response_model=List[CategoryTotal],
    tags=["Reporting"],
)
def get_category_summary(
    month: str = Query(...),
    skill_info: Optional[dict] = Depends(check_skill_discover),
):
    # If skill discovery triggered, return skill info instead of querying DB
    if skill_info:
        return skill_info

    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            f"""
            SELECT category, ROUND(SUM(price), 2) AS total_amount, COUNT(*) AS record_count
            FROM "{TABLE_NAME}"
            WHERE UPPER(month) = UPPER(?)
            GROUP BY category
            ORDER BY total_amount DESC;
            """,
            (month.strip(),),
        )
        return [dict(row) for row in cursor.fetchall()]


if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("PORT", 8000))
    print(f"[*] Starting Bob Fruitlet API on http://127.0.0.1:{port}")
    print(f"[*] Documentation: http://127.0.0.1:{port}/docs")
    uvicorn.run("server:app", host="127.0.0.1", port=port, reload=True)