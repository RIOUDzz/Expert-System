import uvicorn
from fastapi import FastAPI, HTTPException, Request, Depends
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel
from typing import List, Optional
import os

from database import init_db, get_connection
from logic import parse_rule_text, ParseError, InferenceEngine, ParsedRule

app = FastAPI(title="Expert System FastTrack")
templates = Jinja2Templates(directory="templates")

# Initialize database on startup
@app.on_event("startup")
def startup():
    init_db()

# Models
class RuleCreate(BaseModel):
    text: str

class InferRequest(BaseModel):
    mode: str  # "forward" or "backward"
    facts: List[str]
    goal: Optional[str] = None

# Routes
@app.get("/", response_class=HTMLResponse)
async def read_root(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})

@app.get("/api/rules")
async def get_rules():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT id, raw_text FROM rules ORDER BY created_at DESC")
    rows = cursor.fetchall()
    conn.close()
    return [{"id": r[0], "raw_text": r[1]} for r in rows]

@app.post("/api/rules")
async def add_rule(rule_data: RuleCreate):
    try:
        parsed = parse_rule_text(rule_data.text)
    except ParseError as e:
        raise HTTPException(status_code=400, detail=str(e))
    
    conn = get_connection()
    cursor = conn.cursor()
    try:
        # Atomic transaction
        cursor.execute("INSERT INTO rules (raw_text) VALUES (?)", (rule_data.text,))
        rule_id = cursor.lastrowid
        
        for i, premise in enumerate(parsed.premises):
            connector = parsed.connectors[i-1] if i > 0 else 'AND'
            cursor.execute("INSERT INTO premises (rule_id, premise, connector) VALUES (?, ?, ?)", 
                         (rule_id, premise, connector))
        
        cursor.execute("INSERT INTO conclusions (rule_id, conclusion) VALUES (?, ?)", 
                     (rule_id, parsed.conclusion))
        
        conn.commit()
        return {"id": rule_id, "status": "success"}
    except Exception as e:
        conn.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        conn.close()

@app.delete("/api/rules/{rule_id}")
async def delete_rule(rule_id: int):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM rules WHERE id = ?", (rule_id,))
    conn.commit()
    conn.close()
    return {"status": "deleted"}

@app.post("/api/infer")
async def run_inference(req: InferRequest):
    # Load rules from DB
    conn = get_connection()
    cursor = conn.cursor()
    
    # Simple join to get rule structure
    cursor.execute("""
        SELECT r.id, c.conclusion FROM rules r 
        JOIN conclusions c ON r.id = c.rule_id
    """)
    rule_rows = cursor.fetchall()
    
    rules = []
    for r_id, conclusion in rule_rows:
        cursor.execute("SELECT premise, connector FROM premises WHERE rule_id = ?", (r_id,))
        p_rows = cursor.fetchall()
        
        premises = [p[0] for p in p_rows]
        # connectors in ParsedRule should be len(premises) - 1
        connectors = [p[1] for p in p_rows[1:]] if len(p_rows) > 1 else []
        
        rules.append(ParsedRule(premises=premises, connectors=connectors, conclusion=conclusion))
    
    conn.close()
    
    engine = InferenceEngine(rules)
    
    if req.mode == "forward":
        derived, fired, steps = engine.run_forward(req.facts)
        return {"derived_facts": derived, "fired_count": len(fired), "steps": steps}
    else:
        if not req.goal:
            raise HTTPException(status_code=400, detail="Goal required for backward chaining")
        success, memory, steps = engine.run_backward(req.goal, req.facts)
        return {"success": success, "steps": steps}

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
