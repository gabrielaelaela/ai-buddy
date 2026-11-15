"""Endpoints for one-day time-off requests."""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from src.database import get_session
from src.models import TimeOffRequest, User
from src.schemas import (
    CancelTimeOffRequest,
    CreateTimeOffRequest,
    DecideTimeOffRequest,
    TimeOffRequestResponse,
)

router = APIRouter(prefix="/api/time-off/requests", tags=["time-off"])
Session = Annotated[AsyncSession, Depends(get_session)]


@router.post("", response_model=TimeOffRequestResponse, status_code=status.HTTP_201_CREATED)
async def create_request(body: CreateTimeOffRequest, session: Session):
    if body.date < date.today():
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Time-off date cannot be in the past")

    employee = await session.get(User, body.user_id)
    if employee is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")
    # Все заявки на отгул направляются непосредственному руководителю команды.
    # Бадди получает только доступ на просмотр заявки, но не на согласование.
    assigned_manager_id = employee.lead_id
    if assigned_manager_id is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "User has no assigned team lead")

    existing = await session.scalar(
        select(TimeOffRequest.request_id).where(
            TimeOffRequest.user_id == body.user_id,
            TimeOffRequest.date == body.date,
            TimeOffRequest.status.in_(("pending", "approved")),
        )
    )
    if existing is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "An active request already exists for this date")

    request = TimeOffRequest(
        user_id=body.user_id, manager_id=assigned_manager_id, date=body.date, status="pending"
    )
    session.add(request)
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        # Covers concurrent submissions; the database has a unique partial index.
        raise HTTPException(
            status.HTTP_409_CONFLICT, "An active request already exists for this date"
        ) from exc
    await session.refresh(request)
    return request


@router.patch("/{request_id}/decision", response_model=TimeOffRequestResponse)
async def decide_request(request_id: int, body: DecideTimeOffRequest, session: Session):
    request = await session.scalar(
        select(TimeOffRequest)
        .where(TimeOffRequest.request_id == request_id)
        .with_for_update()
    )
    if request is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Request not found")
    # Решение доступно только руководителю, которому заявка была адресована.
    # Даже назначенный бадди не может одобрить или отклонить её.
    if body.manager_id != request.manager_id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only the assigned team lead can decide this request")
    if request.status != "pending":
        raise HTTPException(status.HTTP_409_CONFLICT, "Only pending requests can be decided")

    request.status = body.decision
    await session.commit()
    await session.refresh(request)
    return request


@router.post("/{request_id}/cancel", response_model=TimeOffRequestResponse)
async def cancel_request(request_id: int, body: CancelTimeOffRequest, session: Session):
    request = await session.scalar(
        select(TimeOffRequest)
        .where(TimeOffRequest.request_id == request_id)
        .with_for_update()
    )
    if request is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Request not found")
    if body.user_id != request.user_id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only the author can cancel a request")
    if request.status not in ("pending", "approved"):
        raise HTTPException(status.HTTP_409_CONFLICT, "Request cannot be cancelled")

    request.status = "cancelled"
    await session.commit()
    await session.refresh(request)
    return request


@router.get("/{request_id}", response_model=TimeOffRequestResponse)
async def get_request(request_id: int, session: Session):
    request = await session.get(TimeOffRequest, request_id)
    if request is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Request not found")
    return request


@router.get("", response_model=list[TimeOffRequestResponse])
async def list_requests(
    session: Session,
    user_id: Annotated[int | None, Query(gt=0)] = None,
    manager_id: Annotated[int | None, Query(gt=0)] = None,
    reviewer_id: Annotated[int | None, Query(gt=0)] = None,
):
    if user_id is None and manager_id is None and reviewer_id is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Provide user_id, manager_id or reviewer_id")

    statement = select(TimeOffRequest)
    if user_id is not None:
        statement = statement.where(TimeOffRequest.user_id == user_id)
    if manager_id is not None:
        statement = statement.where(TimeOffRequest.manager_id == manager_id)
    if reviewer_id is not None:
        statement = statement.join(User, User.user_id == TimeOffRequest.user_id).where(
            (User.buddy_id == reviewer_id) | (User.lead_id == reviewer_id)
        )
    result = await session.scalars(statement.order_by(TimeOffRequest.created_at.desc(), TimeOffRequest.request_id.desc()))
    return list(result)
