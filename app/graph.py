import os
from typing import Literal, TypedDict

import psycopg
from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt
from psycopg.rows import dict_row
from pydantic import BaseModel, Field

load_dotenv()


# 1. Strict schema for LLM output
class DraftOutput(BaseModel):
    summary: str = Field(description="Concise action plan summary")
    risk_level: Literal["low", "medium", "high"]


# 2. Typed graph state
class AgentState(TypedDict):
    task: str
    draft: str
    risk_level: str
    status: str


# Leave temperature unset on Gemini 3.0+ models (auto-defaults to 1.0 per API best practices)
llm = ChatGoogleGenerativeAI(model="gemini-3.5-flash-lite",timeout=20,
    max_retries=1,)
structured_llm = llm.with_structured_output(DraftOutput)


# 3. Draft node (safe to re-run, no side effects)
def draft_node(state: AgentState) -> dict:
    result = structured_llm.invoke(
        f"Prepare a concise action plan for: {state['task']}"
    )
    return {
        "draft": result.summary,
        "risk_level": result.risk_level,
        "status": "pending_approval",
    }


# 4. Human-in-the-loop gate (pauses & saves state to Postgres)
def approval_gate(state: AgentState) -> dict:
    decision = interrupt(
        {
            "action": "approve_draft",
            "draft": state["draft"],
            "risk_level": state["risk_level"],
        }
    )
    if decision.get("approved"):
        return {"status": "approved"}
    return {"status": "rejected"}


# 5. Side-effect node (runs ONLY after approval)
def execute_node(state: AgentState) -> dict:
    if state["status"] != "approved":
        return {"status": "cancelled"}
    # Real client side effects (Slack, email, DB writes) go here
    return {"status": "executed"}


def get_checkpointer() -> PostgresSaver:
    conn = psycopg.connect(
        os.environ["POSTGRES_URI"],
        autocommit=True,
        row_factory=dict_row,
    )
    checkpointer = PostgresSaver(conn)
    checkpointer.setup()  # Creates checkpoint tables on first run
    return checkpointer


def build_graph():
    builder = StateGraph(AgentState)
    builder.add_node("draft", draft_node)
    builder.add_node("approval_gate", approval_gate)
    builder.add_node("execute", execute_node)

    builder.add_edge(START, "draft")
    builder.add_edge("draft", "approval_gate")
    builder.add_edge("approval_gate", "execute")
    builder.add_edge("execute", END)

    return builder.compile(checkpointer=get_checkpointer())