"""Authenticated Worklist API, registered independently from the existing features."""
from datetime import date
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

import worklist_db as storage

Status = Literal['received', 'accepted', 'in_progress', 'on_hold', 'completed', 'rejected', 'cancelled']
Category = Literal['Broadband', 'CCTV', 'Website / Software', 'Other']
Priority = Literal['low', 'normal', 'high']
Text = Annotated[str, Field(max_length=200)]


class ChecklistItem(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    id: UUID
    title: Annotated[str, Field(min_length=1, max_length=200)]
    done: bool = False


class WorkFields(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    title: Annotated[str, Field(min_length=1, max_length=160)]
    description: Annotated[str, Field(max_length=4000)] = ''
    customer: Text = ''
    phone: Annotated[str, Field(max_length=40)] = ''
    location: Annotated[str, Field(max_length=500)] = ''
    category: Category = 'Other'
    status: Status = 'received'
    priority: Priority = 'normal'
    progress: Annotated[int, Field(ge=0, le=100, strict=True)] = 0
    assigned_to: Text = ''
    received_on: date
    due_date: date | None = None
    reason: Annotated[str, Field(max_length=1000)] = ''
    rejected_by: Text = ''
    checklist: Annotated[list[ChecklistItem], Field(max_length=50)] = Field(default_factory=list)
    note: Annotated[str, Field(max_length=2000)] = ''

    @field_validator('due_date', mode='before')
    @classmethod
    def blank_date(cls, value):
        return None if value == '' else value

    @model_validator(mode='after')
    def validate_work(self):
        if self.due_date and self.due_date < self.received_on:
            raise ValueError('Deadline cannot be before the received date')
        if self.status in ('rejected', 'on_hold', 'cancelled') and not self.reason:
            raise ValueError('A reason is required for rejected, on-hold or cancelled work')
        if self.status == 'rejected' and not self.rejected_by:
            raise ValueError('Enter who rejected the work')
        ids = [c.id for c in self.checklist]
        if len(ids) != len(set(ids)):
            raise ValueError('Checklist entries must have unique IDs')
        return self

    def data(self):
        result = self.model_dump(mode='json')
        result['due_date'] = result['due_date'] or ''
        return result


class CreateWork(WorkFields):
    request_id: UUID


class UpdateWork(WorkFields):
    version: Annotated[int, Field(ge=1)]


class ArchiveWork(BaseModel):
    model_config = ConfigDict(extra='forbid')
    version: Annotated[int, Field(ge=1)]
    archived: bool


def _call(fn, *args, **kwargs):
    try:
        return fn(*args, **kwargs)
    except storage.WorklistError as exc:
        raise HTTPException(status_code=exc.status, detail=exc.message) from exc


def build_router(require_auth):
    router = APIRouter(prefix='/api/worklist', tags=['Worklist'], dependencies=[Depends(require_auth)])

    @router.get('')
    def list_work(q: str = Query('', max_length=200), status: Status | None = None,
                  category: Category | None = None, priority: Priority | None = None,
                  assigned_to: str = Query('', max_length=200), date_from: date | None = None,
                  date_to: date | None = None, archived: bool = False, overdue: bool = False,
                  page: int = Query(1, ge=1), page_size: int = Query(15, ge=1, le=100)):
        if date_from and date_to and date_from > date_to:
            raise HTTPException(422, 'The end date must be on or after the start date')
        return _call(storage.listing, q=q.strip(), status=status or '', category=category or '',
                     priority=priority or '', assigned_to=assigned_to,
                     date_from=date_from.isoformat() if date_from else '', date_to=date_to.isoformat() if date_to else '',
                     archived=archived, overdue=overdue, page=page, page_size=page_size)

    @router.post('', status_code=201)
    def create_work(body: CreateWork):
        return _call(storage.create, body.data())

    @router.get('/{work_id}')
    def get_work(work_id: UUID):
        return _call(storage.detail, str(work_id))

    @router.put('/{work_id}')
    def update_work(work_id: UUID, body: UpdateWork):
        return _call(storage.update, str(work_id), body.data())

    @router.post('/{work_id}/archive')
    def archive_work(work_id: UUID, body: ArchiveWork):
        return _call(storage.archive, str(work_id), body.version, body.archived)

    @router.delete('/{work_id}')
    def delete_work(work_id: UUID, version: int = Query(..., ge=1)):
        return _call(storage.delete, str(work_id), version)

    return router
