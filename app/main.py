from fastapi import FastAPI
from langgraph.types import Command
from pydantic import BaseModel

from app.graph import build_graph

app = FastAPI(title="Production LangGraph Starter")
graph = build_graph()


class RunRequest(BaseModel):
    thread_id: str
    task: str


class ApproveRequest(BaseModel):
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