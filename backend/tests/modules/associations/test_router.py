import uuid
from datetime import datetime, timezone

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.infrastructure.database import get_db
from app.modules.associations import router as associations_router
from app.modules.associations.schemas import BoardSummaryResponse, GameSessionResponse, MoveActionResponse, \
    SessionColumnResponse
from app.modules.identity.router import get_current_user


def _fake_game_response(game_id: uuid.UUID, board_id: uuid.UUID) -> GameSessionResponse:
    now = datetime.now(timezone.utc)
    return GameSessionResponse(
        id=game_id,
        board_id=board_id,
        status='in_progress',
        score=0,
        is_final_solved=False,
        started_at=now,
        expires_at=now,
        finished_at=None,
        remaining_seconds=120,
        final_solution=None,
        columns=[
            SessionColumnResponse(
                label=label,
                is_solved=False,
                points_awarded=0,
                solution=None,
                clues=[],
            )
            for label in ('A', 'B', 'C', 'D')
        ],
    )


def _build_test_client(monkeypatch) -> tuple[TestClient, uuid.UUID, uuid.UUID]:
    app = FastAPI()
    app.include_router(associations_router.router)

    user_id = uuid.uuid4()
    board_id = uuid.uuid4()
    game_id = uuid.uuid4()

    class DummyUser:
        id = user_id

    async def override_db():
        yield object()

    async def override_user():
        return DummyUser()

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_current_user] = override_user

    async def fake_list_boards(db):
        return [
            BoardSummaryResponse(
                id=board_id,
                final_solution='Forest',
                is_active=True,
                created_at=datetime.now(timezone.utc),
            )
        ]

    async def fake_reveal_field(db, user_id, game_id, request):
        return MoveActionResponse(
            correct=None,
            points_earned=0,
            resolved_solution=None,
            game=_fake_game_response(game_id, board_id),
        )

    monkeypatch.setattr(associations_router, 'list_all_boards', fake_list_boards)
    monkeypatch.setattr(associations_router, 'reveal_field', fake_reveal_field)

    return TestClient(app), board_id, game_id


def test_list_boards_endpoint(monkeypatch):
    client, board_id, _ = _build_test_client(monkeypatch)
    res = client.get('/associations/boards')
    assert res.status_code == 200
    assert res.json()[0]['id'] == str(board_id)


def test_reveal_endpoint_rejects_non_uuid_game_id(monkeypatch):
    client, _, _ = _build_test_client(monkeypatch)
    res = client.post(
        '/associations/games/not-a-uuid/reveal',
        json={'column': 'A', 'position': 1},
    )
    assert res.status_code == 422


def test_reveal_endpoint_success(monkeypatch):
    client, _, game_id = _build_test_client(monkeypatch)
    res = client.post(
        f'/associations/games/{game_id}/reveal',
        json={'column': 'A', 'position': 1},
    )
    assert res.status_code == 200
    assert res.json()['game']['id'] == str(game_id)
