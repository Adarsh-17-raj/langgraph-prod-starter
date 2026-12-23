from fastapi import FastAPI
from langgraph.types import Command
from pydantic import BaseModel
from fastapi.responses import FileResponse
from app.graph import build_graph
from app.sql_graph import build_sql_graph

app = FastAPI(title="Production LangGraph Starter")
@app.get("/")
def serve_ui():
    return FileResponse("static/index.html")

graph = build_graph()
sql_graph = build_sql_graph()


class RunRequest(BaseModel):
    thread_id: str
    task: str


class ApproveRequest(BaseModel):
    thread_id: str
    approved: bool


class SqlAskRequest(BaseModel):
    thread_id: str
    question: str


class SqlApproveRequest(BaseModel):
    thread_id: str
    approved: bool


@app.post("/run")
def run_agent(req: RunRequest):
    config = {"configurable": {"thread_id": req.thread_id}}
    result = graph.invoke({"task": req.task}, config=config)
    return {"thread_id": req.thread_id, "state": result}


@app.post("/approve")
def approve_agent(req: ApproveRequest):
    config = {"configurable": {"thread_id": req.thread_id}}
    result = graph.invoke(
        Command(resume={"approved": req.approved}),
        config=config,
    )
    return {"thread_id": req.thread_id, "state": result}


@app.post("/sql/ask")
def ask_sql(req: SqlAskRequest):
    config = {"configurable": {"thread_id": req.thread_id}}
    result = sql_graph.invoke(
        {"question": req.question, "retries": 0},
        config=config,
    )
    return {"thread_id": req.thread_id, "state": result}


@app.post("/sql/approve")
def approve_sql(req: SqlApproveRequest):
    config = {"configurable": {"thread_id": req.thread_id}}
    result = sql_graph.invoke(
        Command(resume={"approved": req.approved}),
        config=config,
    )
    return {"thread_id": req.thread_id, "state": result}