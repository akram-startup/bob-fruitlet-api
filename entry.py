"""Bob Fruitlet API on Cloudflare Python Workers + Cloudflare D1."""

from datetime import datetime, timezone
from typing import List, Optional
import re
from fastapi import FastAPI, HTTPException, Query, Request, status, Body
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from workers import asgi

app = FastAPI(
    title="Bob Fruitlet Cloudflare Edge API",
    description="Running on Cloudflare Python Workers + Cloudflare D1",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

TABLE_NAME = "exp_bob_fruitlet__expenses_fruitlet"


class ExpenseInput(BaseModel):
  date: str = Field(
      ..., examples=["23/6/2026"], description="Date as recorded (DD/MM/YYYY)"
  )
  month: str = Field(..., examples=["JUNE"])
  items: str = Field(
      ..., examples=["Apple"], description="Purchased item/service name"
  )
  category: str = Field(..., examples=["FRUITS"])
  quantity: float = Field(..., gt=0, examples=[1.0])
  unit: str = Field(..., examples=["KILOGRAM"])
  price: float = Field(..., ge=0, examples=[220.0], description="Cost in INR")
  flag: str = Field(
      ..., examples=["KITCHEN"], description="Cost center allocation"
  )


class ExpenseRecord(ExpenseInput):
  id: int = Field(..., examples=[1])
  created_at: Optional[str] = Field(
      default=None, examples=["2026-11-20T10:00:00Z"]
  )


class CategoryTotal(BaseModel):
  category: str = Field(..., examples=["FRUITS"])
  total_amount: float = Field(..., examples=[135076.5])
  record_count: int = Field(..., examples=[487])


def get_db(request: Request):
  # Access D1 binding - try multiple approaches for Cloudflare Python Workers
  try:
    # Method 1: Try request.scope.get("env") (ASGI standard)
    env = request.scope.get("env")
    if env is not None:
      possible_names = ["bob_fruitlet_db", "bob_fruitlet_db_v2", "DB"]
      for name in possible_names:
        db = getattr(env, name, None)
        if db is not None:
          return db

    # Method 2: Try request.state.env (FastAPI specific)
    if hasattr(request, 'state') and hasattr(request.state, 'env'):
      env = request.state.env
      for name in possible_names:
        db = getattr(env, name, None)
        if db is not None:
          return db

    # Method 3: Try request.env directly (some workers implementations)
    if hasattr(request, 'env'):
      env = request.env
      for name in possible_names:
        db = getattr(env, name, None)
        if db is not None:
          return db

    # Method 4: Try global variable (injected by workers runtime)
    import os
    # Check if binding is in environment variables
    # This is unlikely but worth checking

    raise Exception("Could not find D1 binding in any known location")
  except HTTPException:
    raise
  except Exception as e:
    raise HTTPException(status_code=500, detail=f"Database connection failed: {str(e)}")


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
    # First try exact match
    key = f"{method.upper()}:{path}"
    if key in SKILL_DESCRIPTIONS:
        return SKILL_DESCRIPTIONS[key]

    # Try to match path templates (e.g., /api/v1/procurement/expenses/1 -> /api/v1/procurement/expenses/{id})
    for template_key, skill in SKILL_DESCRIPTIONS.items():
        if not template_key.startswith(f"{method.upper()}:"):
            continue
        template_path = skill["path"]
        # Check if this is a template with path parameters
        if "{" in template_path and "}" in template_path:
            # Convert template to regex pattern
            import re
            pattern = re.sub(r"\{[^}]+\}", r"[^/]+", template_path)
            pattern = "^" + pattern + "$"
            if re.match(pattern, path):
                return skill

    return {
        "path": path,
        "method": method.upper(),
        "summary": f"{method.upper()} {path}",
        "description": f"Endpoint for {method.upper()} {path}",
        "parameters": []
    }


def check_skill_discover(request: Request) -> Optional[dict]:
    x_skill_discover = request.headers.get("x-skill-discover")
    if x_skill_discover and x_skill_discover.lower() == "true":
        method = request.method
        path = request.url.path
        return get_skill_for_endpoint(method, path)
    return None


@app.get("/debug/db-info")
async def debug_db_info(request: Request):
    """Debug endpoint to check D1 binding"""
    try:
        env = request.scope.get("env")
        info = {
            "has_env_in_scope": env is not None,
            "env_type": str(type(env)) if env else None,
            "env_attrs": [a for a in dir(env) if not a.startswith('_')] if env else [],
            "request_state_attrs": [a for a in dir(request.state) if not a.startswith('_')] if hasattr(request, 'state') else [],
            "request_attrs": [a for a in dir(request) if not a.startswith('_') and a not in ['scope', 'headers', 'query_params', 'method', 'url', 'client']][:20],
        }
        if env:
            for name in ["bob_fruitlet_db", "bob_fruitlet_db_v2", "DB"]:
                db = getattr(env, name, None)
                if db:
                    info[f"found_binding_{name}"] = True
        return info
    except Exception as e:
        return {"error": str(e)}


@app.get(
    "/api/v1/procurement/expenses",
    tags=["Procurement"],
)
async def get_expenses(
    request: Request,
    date: Optional[str] = Query(None),
    category: Optional[str] = Query(None),
    flag: Optional[str] = Query(None),
    limit: int = Query(20, ge=1, le=500),
):
  skill_info = check_skill_discover(request)
  if skill_info:
    # Return skill info without response model validation
    return skill_info

  try:
    db = get_db(request)
    query = f'SELECT rowid AS id, date, month, items, category, quantity, unit, price, flag FROM "{TABLE_NAME}" WHERE 1=1'
    params = []

    if date:
      query += " AND date LIKE ?"
      params.append(f"%{date.strip()}%")
    if category:
      query += " AND LOWER(category) = LOWER(?)"
      params.append(category.strip().lower())
    if flag:
      query += " AND LOWER(flag) = LOWER(?)"
      params.append(flag.strip().lower())

    query += " ORDER BY rowid DESC LIMIT ?"
    params.append(limit)

    stmt = db.prepare(query)
    if params:
      stmt = stmt.bind(*params)
    res = await stmt.all()
    # res.results is already a list of dicts in the new D1 API
    return res.results
  except Exception as e:
    raise HTTPException(status_code=500, detail=f"Query failed: {str(e)}")
  return res.results.to_py()

@app.post(
    "/api/v1/procurement/expenses",
    status_code=status.HTTP_201_CREATED,
    tags=["Procurement"],
)
async def add_expense(request: Request, payload: Optional[ExpenseInput] = Body(None)):
  skill_info = check_skill_discover(request)
  if skill_info:
    return skill_info

  if payload is None:
    raise HTTPException(status_code=400, detail="Request body required")

  try:
    db = get_db(request)
    now_iso = datetime.now(timezone.utc).isoformat()

    insert_query = f"""
      INSERT INTO "{TABLE_NAME}" (date, month, items, category, quantity, unit, price, flag)
      VALUES (?, ?, ?, ?, ?, ?, ?, ?);
      """
    insert_stmt = db.prepare(insert_query).bind(
      payload.date.strip(),
      payload.month.strip().upper(),
      payload.items.strip(),
      payload.category.strip().upper(),
      payload.quantity,
      payload.unit.strip().upper(),
      payload.price,
      payload.flag.strip().upper(),
    )
    await insert_stmt.run()

    # Fetch the newly committed record
    last_record_stmt = db.prepare(
      f'SELECT rowid AS id, date, month, items, category, quantity, unit, price, flag FROM "{TABLE_NAME}" ORDER BY rowid DESC LIMIT 1;'
    )
    res = await last_record_stmt.first()
    record = dict(res) if res else {}
    record["created_at"] = now_iso
    return record
  except Exception as e:
    raise HTTPException(status_code=500, detail=f"Insert failed: {str(e)}")


@app.get(
    "/api/v1/procurement/expenses/search-by-item",
    tags=["Procurement"],
)
async def search_expenses_by_item(
    request: Request, item_name: Optional[str] = Query(None, min_length=1)
):
  skill_info = check_skill_discover(request)
  if skill_info:
    return skill_info

  if item_name is None:
    raise HTTPException(status_code=400, detail="item_name query parameter required")

  try:
    db = get_db(request)
    query = f'SELECT rowid AS id, date, month, items, category, quantity, unit, price, flag FROM "{TABLE_NAME}" WHERE LOWER(items) LIKE LOWER(?) ORDER BY rowid DESC LIMIT 50;'
    res = await db.prepare(query).bind(f"%{item_name.strip()}%").all()
    return res.results
  except Exception as e:
    raise HTTPException(status_code=500, detail=f"Search failed: {str(e)}")


@app.get(
    "/api/v1/procurement/expenses/{id}",
    tags=["Procurement"],
)
async def get_expense_by_id(request: Request, id: int):
  skill_info = check_skill_discover(request)
  if skill_info:
    return skill_info

  try:
    db = get_db(request)
    res = (
        await db.prepare(
            f'SELECT rowid AS id, date, month, items, category, quantity, unit, price, flag FROM "{TABLE_NAME}" WHERE rowid = ?;'
        )
        .bind(id)
        .first()
    )
    if not res:
      raise HTTPException(status_code=404, detail=f"Expense ID {id} not found")
    return dict(res)
  except Exception as e:
    raise HTTPException(status_code=500, detail=f"Query failed: {str(e)}")


@app.get(
    "/api/v1/reports/category-summary",
    tags=["Reporting"],
)
async def get_category_summary(request: Request, month: Optional[str] = Query(None)):
  skill_info = check_skill_discover(request)
  if skill_info:
    return skill_info

  if month is None:
    raise HTTPException(status_code=400, detail="month query parameter required")

  try:
    db = get_db(request)
    query = f"""
      SELECT category, ROUND(SUM(price), 2) AS total_amount, COUNT(*) AS record_count
      FROM "{TABLE_NAME}"
      WHERE UPPER(month) = UPPER(?)
      GROUP BY category
      ORDER BY total_amount DESC;
      """
    res = await db.prepare(query).bind(month.strip().upper()).all()
    return res.results
  except Exception as e:
    raise HTTPException(status_code=500, detail=f"Query failed: {str(e)}")


# Cloudflare Worker entrypoint
Default = asgi.entrypoint(app)