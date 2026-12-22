from datetime import datetime, timedelta, timezone
from typing import Literal, cast
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.associations.models import AssociationBoard, AssociationBoardClue, AssociationBoardColumn, \
    AssociationGameSession, AssociationGameStatus, AssociationSessionClue, AssociationSessionColumn
from app.modules.associations.schemas import BoardSummaryResponse, CreateBoardColumnInput, CreateBoardRequest, \
    GameSessionResponse, GuessColumnRequest, GuessFinalRequest, MoveActionResponse, RevealRequest, SessionClueResponse, \
    SessionColumnResponse

GAME_DURATION_SECONDS = 120
FINAL_SOLUTION_BONUS = 4


def _normalize_text(value: str) -> str:
    return ' '.join(value.strip().lower().split())


def _build_board_column(column_input: CreateBoardColumnInput) -> AssociationBoardColumn:
    clues = [AssociationBoardClue(position=clue.position, text=clue.text) for clue in column_input.clues]
    return AssociationBoardColumn(
        label=column_input.label,
        solution=column_input.solution,
        accepted_solutions=column_input.accepted_solutions,
        clues=clues,
    )


async def _get_session_or_404(db: AsyncSession, user_id: UUID, game_id: UUID) -> AssociationGameSession:
    statement = (
        select(AssociationGameSession)
        .options(
            selectinload(AssociationGameSession.board),
            selectinload(AssociationGameSession.columns).selectinload(
                AssociationSessionColumn.board_column
            ),
            selectinload(AssociationGameSession.columns)
            .selectinload(AssociationSessionColumn.clues)
            .selectinload(AssociationSessionClue.board_clue),
        )
        .where(
            AssociationGameSession.id == game_id,
            AssociationGameSession.user_id == user_id,
        )
    )
    result = await db.execute(statement)
    session = result.scalars().first()
    if session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail='Game not found',
        )
    return session


async def _ensure_session_active(db: AsyncSession, session: AssociationGameSession, now: datetime) -> None:
    if session.status != AssociationGameStatus.IN_PROGRESS.value:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail='Game session is not active',
        )

    if session.expires_at <= now:
        session.status = AssociationGameStatus.EXPIRED.value
        session.finished_at = now
        await db.commit()
        await db.refresh(session)
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail='Game timer has expired',
        )


def _get_session_column(session: AssociationGameSession, label: str) -> AssociationSessionColumn:
    column = next((col for col in session.columns if col.label == label), None)
    if column is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail='Column not found',
        )
    return column


def _as_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _build_game_session_response(session: AssociationGameSession, now: datetime | None = None) -> GameSessionResponse:
    current_time = _as_utc(now or datetime.now(timezone.utc))
    expires_at = _as_utc(session.expires_at)
    remaining_seconds = max(0, int((expires_at - current_time).total_seconds()))

    is_finished = session.status != AssociationGameStatus.IN_PROGRESS.value
    reveal_final = session.is_final_solved or is_finished

    columns_response: list[SessionColumnResponse] = []
    for column in sorted(session.columns, key=lambda col: col.label):
        reveal_column_solution = column.is_solved or is_finished

        clues_response = [
            SessionClueResponse(
                position=clue.position,
                is_revealed=clue.is_revealed,
                text=clue.board_clue.text if clue.is_revealed else None,
            )
            for clue in sorted(column.clues, key=lambda item: item.position)
        ]

        columns_response.append(
            SessionColumnResponse(
                label=cast(Literal['A', 'B', 'C', 'D'], column.label),
                is_solved=column.is_solved,
                points_awarded=column.points_awarded,
                solution=column.board_column.solution if reveal_column_solution else None,
                clues=clues_response,
            )
        )

    return GameSessionResponse(
        id=session.id,
        board_id=session.board_id,
        status=session.status,
        score=session.score,
        is_final_solved=session.is_final_solved,
        started_at=session.started_at,
        expires_at=session.expires_at,
        finished_at=session.finished_at,
        remaining_seconds=remaining_seconds,
        final_solution=session.board.final_solution if reveal_final else None,
        columns=columns_response,
    )


async def create_new_board(db: AsyncSession, user_id: UUID, request: CreateBoardRequest) -> BoardSummaryResponse:
    columns = [_build_board_column(column) for column in request.columns]

    board = AssociationBoard(
        final_solution=request.final_solution,
        accepted_final_solutions=request.accepted_final_solutions,
        is_active=True,
        created_by_user_id=user_id,
        columns=columns,
    )

    db.add(board)
    await db.commit()
    await db.refresh(board)
    return BoardSummaryResponse.model_validate(board)


async def list_all_boards(db: AsyncSession) -> list[BoardSummaryResponse]:
    statement = select(AssociationBoard).order_by(AssociationBoard.created_at.desc())
    result = await db.execute(statement)
    boards = result.scalars().all()
    return [BoardSummaryResponse.model_validate(board) for board in boards]


async def start_new_game(db: AsyncSession, user_id: UUID, board_id: UUID | None = None) -> GameSessionResponse:
    board_statement = (
        select(AssociationBoard)
        .options(selectinload(AssociationBoard.columns).selectinload(AssociationBoardColumn.clues))
        .where(AssociationBoard.is_active.is_(True))
    )
    if board_id is not None:
        board_statement = board_statement.where(AssociationBoard.id == board_id)

    board_result = await db.execute(board_statement)
    board = board_result.scalars().first()
    if board is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail='Board not found',
        )

    now = datetime.now(timezone.utc)
    session_columns = [
        AssociationSessionColumn(
            board_column_id=column.id,
            label=column.label,
            is_solved=False,
            points_awarded=0,
            clues=[
                AssociationSessionClue(board_clue_id=clue.id, position=clue.position, is_revealed=False)
                for clue in column.clues
            ],
        )
        for column in board.columns
    ]

    session = AssociationGameSession(
        user_id=user_id,
        board_id=board.id,
        status=AssociationGameStatus.IN_PROGRESS.value,
        score=0,
        is_final_solved=False,
        started_at=now,
        expires_at=now + timedelta(seconds=GAME_DURATION_SECONDS),
        finished_at=None,
        columns=session_columns,
    )

    db.add(session)
    await db.commit()

    loaded_session = await _get_session_or_404(db=db, user_id=user_id, game_id=session.id)
    return _build_game_session_response(session=loaded_session, now=now)


async def get_game_session(db: AsyncSession, user_id: UUID, game_id: UUID) -> GameSessionResponse:
    session = await _get_session_or_404(db=db, user_id=user_id, game_id=game_id)
    now = datetime.now(timezone.utc)

    if session.status == AssociationGameStatus.IN_PROGRESS.value and session.expires_at <= now:
        session.status = AssociationGameStatus.EXPIRED.value
        session.finished_at = now
        await db.commit()
        session = await _get_session_or_404(db=db, user_id=user_id, game_id=game_id)

    return _build_game_session_response(session=session, now=now)


async def reveal_field(db: AsyncSession, user_id: UUID, game_id: UUID, request: RevealRequest) -> MoveActionResponse:
    session = await _get_session_or_404(db=db, user_id=user_id, game_id=game_id)
    now = datetime.now(timezone.utc)
    await _ensure_session_active(db=db, session=session, now=now)

    column = _get_session_column(session=session, label=request.column)
    if column.is_solved:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail='Column is already solved',
        )

    clue = next((item for item in column.clues if item.position == request.position), None)
    if clue is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail='Clue not found',
        )

    if not clue.is_revealed:
        clue.is_revealed = True
        await db.commit()
        session = await _get_session_or_404(db=db, user_id=user_id, game_id=game_id)

    return MoveActionResponse(
        correct=None,
        points_earned=0,
        resolved_solution=None,
        game=_build_game_session_response(session=session, now=now),
    )


async def guess_column_solution(db: AsyncSession, user_id: UUID, game_id: UUID, request: GuessColumnRequest) -> MoveActionResponse:
    session = await _get_session_or_404(db=db, user_id=user_id, game_id=game_id)
    now = datetime.now(timezone.utc)
    await _ensure_session_active(db=db, session=session, now=now)

    column = _get_session_column(session=session, label=request.column)
    if column.is_solved:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail='Column is already solved',
        )

    accepted = {
        _normalize_text(column.board_column.solution),
        *(_normalize_text(item) for item in column.board_column.accepted_solutions),
    }
    is_correct = _normalize_text(request.guess) in accepted

    points_earned = 0
    resolved_solution: str | None = None

    if is_correct:
        unopened_clues = sum(1 for clue in column.clues if not clue.is_revealed)
        points_earned = 1 + 2 * unopened_clues
        column.is_solved = True
        column.points_awarded = points_earned
        session.score += points_earned
        resolved_solution = column.board_column.solution

        for clue in column.clues:
            clue.is_revealed = True

        await db.commit()
        session = await _get_session_or_404(db=db, user_id=user_id, game_id=game_id)

    return MoveActionResponse(
        correct=is_correct,
        points_earned=points_earned,
        resolved_solution=resolved_solution,
        game=_build_game_session_response(session=session, now=now),
    )


async def guess_final_solution(db: AsyncSession, user_id: UUID, game_id: UUID, request: GuessFinalRequest) -> MoveActionResponse:
    session = await _get_session_or_404(db=db, user_id=user_id, game_id=game_id)
    now = datetime.now(timezone.utc)
    await _ensure_session_active(db=db, session=session, now=now)

    accepted = {
        _normalize_text(session.board.final_solution),
        *(_normalize_text(item) for item in session.board.accepted_final_solutions),
    }
    is_correct = _normalize_text(request.guess) in accepted

    points_earned = 0
    resolved_solution: str | None = None

    if is_correct:
        unsolved_columns_score = sum(
            1 + 2 * sum(1 for clue in col.clues if not clue.is_revealed)
            for col in session.columns
            if not col.is_solved
        )
        points_earned = FINAL_SOLUTION_BONUS + unsolved_columns_score
        session.score += points_earned
        session.is_final_solved = True
        session.status = AssociationGameStatus.SOLVED.value
        session.finished_at = now
        resolved_solution = session.board.final_solution

        for col in session.columns:
            if not col.is_solved:
                col.is_solved = True
                col.points_awarded = 1 + 2 * sum(
                    1 for clue in col.clues if not clue.is_revealed
                )
            for clue in col.clues:
                clue.is_revealed = True

        await db.commit()
        session = await _get_session_or_404(db=db, user_id=user_id, game_id=game_id)

    return MoveActionResponse(
        correct=is_correct,
        points_earned=points_earned,
        resolved_solution=resolved_solution,
        game=_build_game_session_response(session=session, now=now),
    )
