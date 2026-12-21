import os
import sqlite3
from typing import Literal, TypedDict

from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt
from pydantic import BaseModel, Field

from app.graph import get_checkpointer

load_dotenv()

SCHEMA_DDL = """
customers(id, name, tier, region)
orders(id, customer_id, amount_usd, status, created_at)
"""


class SqlPlan(BaseModel):
    sql: str = Field(description="Read-only SQLite SELECT query")
    explanation: str = Field(description="One-line explanation of what the query returns")


class SqlState(TypedDict):
    question: str
    sql: str
    error: str
    retries: int
    rows: list[dict]
    status: str


llm = ChatGoogleGenerativeAI(
    model="gemini-3.5-flash-lite",
    timeout=20,
    max_retries=1,
)
planner_llm = llm.with_structured_output(SqlPlan)


def generate_sql(state: SqlState) -> dict:
    prompt = (
        f"Schema:\n{SCHEMA_DDL}\n"
        f"Question: {state['question']}\n"
        f"Previous error (if any): {state.get('error', '')}\n"
        "Write a single SQLite SELECT query using only the listed tables and columns."
    )
    plan = planner_llm.invoke(prompt)
    return {
        "sql": plan.sql.strip(),
        "retries": state.get("retries", 0) + (1 if state.get("error") else 0),
        "status": "drafted",
    }


def execute_readonly_sql(state: SqlState) -> dict:
    sql_upper = state["sql"].lstrip().upper()
    if not sql_upper.startswith("SELECT"):
        return {
            "error": "Only SELECT queries are allowed.",
            "rows": [],
            "status": "blocked",
        }
    try:
        conn = sqlite3.connect("data/sales.db")
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()
        rows = [dict(r) for r in cur.execute(state["sql"]).fetchall()]
        conn.close()
        return {"rows": rows, "error": "", "status": "verified"}
    except Exception as exc:
        return {"error": str(exc), "rows": [], "status": "repair_needed"}


def route_after_exec(state: SqlState) -> Literal["repair", "approval_gate", "fail"]:
    if state["status"] == "verified":
        return "approval_gate"
    if state.get("retries", 0) < 2:
        return "repair"
    return "fail"


def approval_gate(state: SqlState) -> dict:
    decision = interrupt({
        "action": "approve_report_export",
        "sql": state["sql"],
        "row_count": len(state["rows"]),
        "preview": state["rows"][:5],
    })
    return {"status": "exported" if decision.get("approved") else "rejected"}


def fail_node(state: SqlState) -> dict:
    return {"status": "failed_after_retries"}


def build_sql_graph():
    builder = StateGraph(SqlState)
    builder.add_node("generate_sql", generate_sql)
    builder.add_node("execute_sql", execute_readonly_sql)
    builder.add_node("approval_gate", approval_gate)
    builder.add_node("fail", fail_node)

    builder.add_edge(START, "generate_sql")
    builder.add_edge("generate_sql", "execute_sql")
    builder.add_conditional_edges(
        "execute_sql",
        route_after_exec,
        {
            "repair": "generate_sql",
            "approval_gate": "approval_gate",
            "fail": "fail",
        },
    )
    builder.add_edge("approval_gate", END)
    builder.add_edge("fail", END)

    return builder.compile(checkpointer=get_checkpointer())