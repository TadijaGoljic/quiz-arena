from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator, ConfigDict

ALLOWED_COLUMNS = {'A', 'B', 'C', 'D'}
COLUMN_POSITIONS = {1, 2, 3, 4}


class RevealRequest(BaseModel):
    column: str = Field(min_length=1, max_length=1)
    position: int = Field(ge=1, le=4)

    @field_validator('column')
    @classmethod
    def column_validator(cls, value: str) -> str:
        normalized_value = value.strip().upper()
        if normalized_value not in ALLOWED_COLUMNS:
            raise ValueError('Column must be one of A, B, C, D')
        return normalized_value


class GuessColumnRequest(BaseModel):
    column: str = Field(min_length=1, max_length=1)
    guess: str = Field(min_length=1, max_length=120)

    @field_validator('column')
    @classmethod
    def column_validator(cls, value: str) -> str:
        normalized_value = value.strip().upper()
        if normalized_value not in ALLOWED_COLUMNS:
            raise ValueError('Column must be one of A, B, C, D')
        return normalized_value

    @field_validator('guess')
    @classmethod
    def guess_validator(cls, value: str) -> str:
        cleaned = ' '.join(value.strip().split())
        if not cleaned:
            raise ValueError('Guess cannot be empty')
        return cleaned


class GuessFinalRequest(BaseModel):
    guess: str = Field(min_length=1, max_length=120)

    @field_validator('guess')
    @classmethod
    def column_validator(cls, value: str) -> str:
        cleaned = ' '.join(value.strip().split())
        if not cleaned:
            raise ValueError('Guess cannot be empty')
        return cleaned


class CreateBoardClueInput(BaseModel):
    position: int = Field(ge=1, le=4)
    text: str = Field(min_length=1, max_length=120)

    @field_validator('text')
    @classmethod
    def clean_text(cls, value: str) -> str:
        cleaned = ' '.join(value.strip().split())
        if not cleaned:
            raise ValueError('Column solution cannot be empty')
        return cleaned


class CreateBoardColumnInput(BaseModel):
    label: str = Field(min_length=1, max_length=1)
    solution: str = Field(min_length=1, max_length=120)
    accepted_solutions: list[str] = Field(default_factory=list)
    clues: list[CreateBoardClueInput] = Field(min_length=4, max_length=4)

    @field_validator('label')
    @classmethod
    def validate_label(cls, value: str) -> str:
        normalized_label = value.strip().upper()
        if normalized_label not in ALLOWED_COLUMNS:
            raise ValueError('Label must be one of A, B, C, D')
        return normalized_label

    @field_validator('solution')
    @classmethod
    def clean_solution(cls, value: str) -> str:
        cleaned = ' '.join(value.strip().split())
        if not cleaned:
            raise ValueError('Clue text cannot be empty')
        return cleaned

    @field_validator('accepted_solutions')
    @classmethod
    def clean_accepted_solutions(cls, values: list[str]) -> list[str]:
        return [' '.join(item.split()) for item in values if ' '.join(item.split())]

    @field_validator('clues')
    @classmethod
    def validate_clues_positions(cls, clues: list[CreateBoardClueInput]) -> list[CreateBoardClueInput]:
        positions = {clue.position for clue in clues}
        if positions != COLUMN_POSITIONS:
            raise ValueError('Column must contain clues for positions 1, 2, 3, and 4')
        return sorted(clues, key=lambda clue: clue.position)


class CreateBoardRequest(BaseModel):
    final_solution: str = Field(min_length=1, max_length=120)
    accepted_final_solutions: list[str] = Field(default_factory=list)
    columns: list[CreateBoardColumnInput] = Field(min_length=4, max_length=4)

    @field_validator('final_solution')
    @classmethod
    def clean_final_solution(cls, value: str) -> str:
        cleaned = ' '.join(value.split())
        if not cleaned:
            raise ValueError('Final solution cannot be empty')
        return cleaned

    @field_validator('accepted_final_solutions')
    @classmethod
    def clean_accepted_final_solutions(cls, values: list[str]) -> list[str]:
        return [' '.join(item.split()) for item in values if ' '.join(item.split())]

    @field_validator('columns')
    @classmethod
    def validate_columns_set(cls, columns: list[CreateBoardColumnInput]) -> list[CreateBoardColumnInput]:
        labels = {col.label for col in columns}
        if labels != ALLOWED_COLUMNS:
            raise ValueError('Board must contain columns A, B, C, and D')
        order = {'A': 0, 'B': 1, 'C': 2, 'D': 3}
        return sorted(columns, key=lambda c: order[c.label])


class BoardSummaryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    final_solution: str
    is_active: bool
    created_at: datetime


class SessionClueResponse(BaseModel):
    position: int = Field(ge=1, le=4)
    is_revealed: bool
    text: str | None = None


class SessionColumnResponse(BaseModel):
    label: Literal['A', 'B', 'C', 'D']
    is_solved: bool
    points_awarded: int
    solution: str | None = None
    clues: list[SessionClueResponse]


class GameSessionResponse(BaseModel):
    id: UUID
    board_id: UUID
    status: str
    score: int
    is_final_solved: bool
    started_at: datetime
    expires_at: datetime
    finished_at: datetime | None = None
    remaining_seconds: int = Field(ge=0)
    final_solution: str | None = None
    columns: list[SessionColumnResponse]


class MoveActionResponse(BaseModel):
    correct: bool | None = None
    points_earned: int = 0
    resolved_solution: str | None = None
    game: GameSessionResponse
