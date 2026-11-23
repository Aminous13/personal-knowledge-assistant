from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.core.security import Confirmations
from app.db import transaction
from app.modules.work import Work


def read_db(request: Request):
    with transaction(request.app.state.engine) as session:
        yield session


def write_db(request: Request):
    with transaction(request.app.state.engine, write=True) as session:
        yield session


ReadDb = Annotated[Session, Depends(read_db, scope="function")]
WriteDb = Annotated[Session, Depends(write_db, scope="function")]


def confirmations(request):
    return Confirmations(request.headers["Authorization"])


def work(request, session):
    return Work(session, request.app.state.clock, confirmations=confirmations(request))
