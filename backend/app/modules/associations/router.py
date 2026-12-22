from uuid import UUID

from fastapi import APIRouter, status, Depends
from fastapi.security import HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.database import get_db
from app.modules.associations.schemas import RevealRequest, CreateBoardRequest, BoardSummaryResponse, \
    MoveActionResponse, GameSessionResponse, GuessColumnRequest, GuessFinalRequest
from app.modules.associations.service import create_new_board, list_all_boards, reveal_field, start_new_game, \
    get_game_session, guess_column_solution, guess_final_solution
from app.modules.identity.models import User
from app.modules.identity.router import get_current_user

router = APIRouter(prefix='/associations', tags=['Associations'])
bearer_scheme = HTTPBearer(auto_error=True)


@router.post(
    path='/boards',
    status_code=status.HTTP_201_CREATED,
    response_model=BoardSummaryResponse
)
async def create_board(
    request: CreateBoardRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    return await create_new_board(db=db, user_id=current_user.id, request=request)


@router.get(
    path='/boards',
    status_code=status.HTTP_200_OK,
    response_model=list[BoardSummaryResponse]
)
async def list_boards(db: AsyncSession = Depends(get_db)):
    return await list_all_boards(db=db)


@router.post(
    path='/games/start',
    status_code=status.HTTP_201_CREATED,
    response_model=GameSessionResponse
)
async def start_game(
    board_id: UUID | None = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    return await start_new_game(db=db, user_id=current_user.id, board_id=board_id)


@router.get(
    path='/games/{game_id}',
    status_code=status.HTTP_200_OK,
    response_model=GameSessionResponse
)
async def retrieve_game(
    game_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    return await get_game_session(db=db, user_id=current_user.id, game_id=game_id)


@router.post(
    path='/games/{game_id}/reveal',
    status_code=status.HTTP_200_OK,
    response_model=MoveActionResponse
)
async def reveal(
    game_id: UUID,
    request: RevealRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    return await reveal_field(game_id=game_id, db=db, user_id=current_user.id, request=request)


@router.post(
    path='/games/{game_id}/guess-column',
    status_code=status.HTTP_200_OK,
    response_model=MoveActionResponse,
)
async def guess_column(
    game_id: UUID,
    request: GuessColumnRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await guess_column_solution(db=db, user_id=current_user.id, game_id=game_id, request=request)


@router.post(
    path='/games/{game_id}/guess-final',
    status_code=status.HTTP_200_OK,
    response_model=MoveActionResponse,
)
async def guess_final(
    game_id: UUID,
    request: GuessFinalRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await guess_final_solution(db=db, user_id=current_user.id, game_id=game_id, request=request)
