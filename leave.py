
import logging
from threading import Lock
from typing import Literal
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

# 1. SETUP

logging.basicConfig(
    level=logging.INFO,
    format="%(levelname)s %(message)s"
)

logger = logging.getLogger(__name__)
app = FastAPI(title="Leave Management")


# 2. MODELS

class LeaveRequest(BaseModel):
    employee_id: int = Field(gt=0)
    days: int = Field(gt=0)


class LeaveDecision(BaseModel):
    decision: Literal["approve", "reject"]


class LeaveRecord(LeaveRequest):
    leave_id: int
    status: Literal[
        "PENDING", "APPROVED", "REJECTED"
    ] = "PENDING"


# 3. REPOSITORY

class LeaveRepository:

    def __init__(self):
        self.balances = {101: 5, 102: 10}
        self.leaves = {}

    def save(self, request):
        leave = LeaveRecord(
            leave_id=len(self.leaves) + 1,
            **request.model_dump()
        )

        self.leaves[leave.leave_id] = leave
        return leave

    def get(self, leave_id):
        return self.leaves.get(leave_id)


repo = LeaveRepository()
lock = Lock()


# 4. ERROR HANDLER

def reject(code, message):
    logger.warning(message)
    raise HTTPException(
        status_code=code,
        detail=message
    )


# 5. SERVICE

def apply_leave(request):

    with lock:

        if request.employee_id not in repo.balances:
            reject(404, "Employee not found")

        if request.days > repo.balances[request.employee_id]:
            reject(409, "Insufficient leave balance")

        leave = repo.save(request)

        logger.info(
            "Leave %s submitted",
            leave.leave_id
        )

        return leave.model_copy()


def decide_leave(leave_id, decision):

    with lock:

        leave = repo.get(leave_id)

        if leave is None:
            reject(404, "Leave not found")

        if leave.status != "PENDING":
            reject(409, "Leave already processed")

        if decision.decision == "approve":

            balance = repo.balances[leave.employee_id]

            if leave.days > balance:
                reject(409, "Insufficient leave balance")

            repo.balances[leave.employee_id] -= leave.days

            leave.status = "APPROVED"

        else:
            leave.status = "REJECTED"

        logger.info(
            "Leave %s: %s",
            leave_id,
            leave.status
        )

        return {
            "leave": leave.model_copy(),
            "remaining_balance":
                repo.balances[leave.employee_id]
        }


# 6. ENDPOINTS

@app.post("/leaves", status_code=201)
def create_leave(request: LeaveRequest):
    return apply_leave(request)


@app.patch("/leaves/{leave_id}")
def update_leave(
    leave_id: int,
    decision: LeaveDecision
):
    return decide_leave(leave_id, decision)
