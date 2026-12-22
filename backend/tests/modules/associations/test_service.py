import uuid
from datetime import datetime, timedelta, timezone
from typing import Self

import pytest
import pytest_asyncio
from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.infrastructure.database import Base
from app.modules.associations import service
from app.modules.associations.models import AssociationGameStatus
from app.modules.associations.schemas import CreateBoardClueInput, CreateBoardColumnInput, CreateBoardRequest, \
    GuessColumnRequest, GuessFinalRequest, RevealRequest


@pytest_asyncio.fixture
async def db_session() -> AsyncSession:
    engine = create_async_engine('sqlite+aiosqlite:///:memory:')
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    async with session_factory() as session:
        yield session

    await engine.dispose()


def _sample_board_request(final_solution: str = 'Šuma') -> CreateBoardRequest:
    columns = []
    for label, sol in [('A', 'Drvo'), ('B', 'Lišće'), ('C', 'Mahovina'), ('D', 'Ptice')]:
        columns.append(
            CreateBoardColumnInput(
                label=label,
                solution=sol,
                accepted_solutions=[sol.lower()],
                clues=[
                    CreateBoardClueInput(position=1, text=f'{label}1'),
                    CreateBoardClueInput(position=2, text=f'{label}2'),
                    CreateBoardClueInput(position=3, text=f'{label}3'),
                    CreateBoardClueInput(position=4, text=f'{label}4'),
                ],
            )
        )
    return CreateBoardRequest(
        final_solution=final_solution,
        accepted_final_solutions=['šuma', 'suma'],
        columns=columns,
    )


@pytest.mark.asyncio
async def test_create_and_list_boards(db_session: AsyncSession):
    user_id = uuid.uuid4()
    created = await service.create_new_board(db_session, user_id, _sample_board_request())

    boards = await service.list_all_boards(db_session)
    assert len(boards) == 1
    assert boards[0].id == created.id
    assert boards[0].final_solution == 'Šuma'


@pytest.mark.asyncio
async def test_start_game_hides_unrevealed_solutions_and_sets_120s_timer(db_session: AsyncSession):
    user_id = uuid.uuid4()
    board = await service.create_new_board(db_session, user_id, _sample_board_request())

    game = await service.start_new_game(db_session, user_id, board_id=board.id)

    assert game.status == AssociationGameStatus.IN_PROGRESS.value
    assert game.score == 0
    assert game.final_solution is None
    assert 0 < game.remaining_seconds <= 120
    assert all(col.solution is None for col in game.columns)
    assert all(clue.text is None for col in game.columns for clue in col.clues)


@pytest.mark.asyncio
async def test_reveal_field_and_score_column_with_formula(db_session: AsyncSession):
    user_id = uuid.uuid4()
    board = await service.create_new_board(db_session, user_id, _sample_board_request())
    game = await service.start_new_game(db_session, user_id, board_id=board.id)

    # Reveal 1 clue in column A -> 3 remain unrevealed -> formula: 1 + 2*3 = 7
    after_reveal = await service.reveal_field(db_session, user_id, game.id, RevealRequest(column='A', position=1))

    assert after_reveal.correct is None
    assert after_reveal.points_earned == 0

    col_a = next(c for c in after_reveal.game.columns if c.label == 'A')
    assert col_a.clues[0].is_revealed is True
    assert col_a.clues[0].text == 'A1'

    guess_res = await service.guess_column_solution(db_session, user_id, game.id,
                                                    GuessColumnRequest(column='A', guess='drvo'))
    assert guess_res.correct is True
    assert guess_res.points_earned == 7
    assert guess_res.resolved_solution == 'Drvo'
    assert guess_res.game.score == 7


@pytest.mark.asyncio
async def test_guess_final_awards_bonus_plus_unsolved_columns(db_session: AsyncSession):
    user_id = uuid.uuid4()
    board = await service.create_new_board(db_session, user_id, _sample_board_request())
    game = await service.start_new_game(db_session, user_id, board_id=board.id)

    # No column is solved and no clue is revealed:
    # each of the 4 columns gives 1 + 2*4 = 9 -> total 36 + bonus 4 = 40
    res = await service.guess_final_solution(db_session, user_id, game.id, GuessFinalRequest(guess='šuma'))

    assert res.correct is True
    assert res.points_earned == 40
    assert res.game.status == AssociationGameStatus.SOLVED.value
    assert res.game.is_final_solved is True
    assert res.game.final_solution == 'Šuma'


@pytest.mark.asyncio
async def test_expired_timer_marks_session_expired_and_rejects_moves(db_session: AsyncSession,
                                                                     monkeypatch: pytest.MonkeyPatch):
    user_id = uuid.uuid4()
    board = await service.create_new_board(db_session, user_id, _sample_board_request())
    game = await service.start_new_game(db_session, user_id, board_id=board.id)

    future_now = datetime.now(timezone.utc) + timedelta(seconds=121)

    class FixedDateTime(datetime):
        @classmethod
        def now(cls, tz=None) -> Self:
            target = future_now if tz is None else future_now.astimezone(tz)
            return cls(target.year, target.month, target.day, target.hour, target.minute, target.second,
                       target.microsecond, tzinfo=target.tzinfo)

    monkeypatch.setattr('app.modules.associations.service.datetime', FixedDateTime)

    with pytest.raises(HTTPException) as exc:
        await service.reveal_field(db_session, user_id, game.id, RevealRequest(column='A', position=1))

    assert exc.value.status_code == 409

    refreshed = await service.get_game_session(db_session, user_id, game.id)
    assert refreshed.status == AssociationGameStatus.EXPIRED.value
    assert refreshed.remaining_seconds == 0
    assert refreshed.final_solution == 'Šuma'


@pytest.mark.asyncio
async def test_user_cannot_access_another_users_game(db_session: AsyncSession):
    owner_id = uuid.uuid4()
    other_user_id = uuid.uuid4()
    board = await service.create_new_board(db_session, owner_id, _sample_board_request())
    game = await service.start_new_game(db_session, owner_id, board_id=board.id)

    with pytest.raises(HTTPException) as exc:
        await service.get_game_session(db_session, other_user_id, game.id)
    assert exc.value.status_code == 404
