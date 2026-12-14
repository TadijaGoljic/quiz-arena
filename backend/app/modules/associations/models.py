import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import String, Boolean, ForeignKey, DateTime, func, UniqueConstraint, Integer
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.infrastructure.database import Base


class AssociationGameStatus(StrEnum):
    IN_PROGRESS = 'in_progress'
    SOLVED = 'solved'
    EXPIRED = 'expired'


class AssociationBoard(Base):
    __tablename__ = "association_boards"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    final_solution: Mapped[str] = mapped_column(String(120), nullable=False)
    accepted_final_solutions: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, default=list
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    columns: Mapped[list["AssociationBoardColumn"]] = relationship(
        back_populates="board",
        cascade="all, delete-orphan",
        order_by="AssociationBoardColumn.label",
    )


class AssociationBoardColumn(Base):
    __tablename__ = "association_board_columns"
    __table_args__ = (
        UniqueConstraint("board_id", "label", name="uq_assoc_board_column_label"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    board_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("association_boards.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    label: Mapped[str] = mapped_column(String(1), nullable=False)  # A, B, C, D
    solution: Mapped[str] = mapped_column(String(120), nullable=False)
    accepted_solutions: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, default=list
    )

    board: Mapped["AssociationBoard"] = relationship(back_populates="columns")
    clues: Mapped[list["AssociationBoardClue"]] = relationship(
        back_populates="column",
        cascade="all, delete-orphan",
        order_by="AssociationBoardClue.position",
    )


class AssociationBoardClue(Base):
    __tablename__ = "association_board_clues"
    __table_args__ = (
        UniqueConstraint("column_id", "position", name="uq_assoc_column_clue_pos"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    column_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("association_board_columns.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    position: Mapped[int] = mapped_column(Integer, nullable=False)  # 1..4
    text: Mapped[str] = mapped_column(String(120), nullable=False)

    column: Mapped["AssociationBoardColumn"] = relationship(back_populates="clues")


class AssociationGameSession(Base):
    __tablename__ = "association_game_sessions"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    board_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("association_boards.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default=AssociationGameStatus.IN_PROGRESS.value,
    )
    score: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_final_solved: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    finished_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    board: Mapped["AssociationBoard"] = relationship()
    columns: Mapped[list["AssociationSessionColumn"]] = relationship(
        back_populates="session",
        cascade="all, delete-orphan",
        order_by="AssociationSessionColumn.label",
    )


class AssociationSessionColumn(Base):
    __tablename__ = "association_session_columns"
    __table_args__ = (
        UniqueConstraint("session_id", "label", name="uq_assoc_session_column_label"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    session_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("association_game_sessions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    board_column_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("association_board_columns.id", ondelete="RESTRICT"),
        nullable=False,
    )
    label: Mapped[str] = mapped_column(String(1), nullable=False)  # A, B, C, D
    is_solved: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    points_awarded: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    session: Mapped["AssociationGameSession"] = relationship(back_populates="columns")
    board_column: Mapped["AssociationBoardColumn"] = relationship()
    clues: Mapped[list["AssociationSessionClue"]] = relationship(
        back_populates="session_column",
        cascade="all, delete-orphan",
        order_by="AssociationSessionClue.position",
    )


class AssociationSessionClue(Base):
    __tablename__ = "association_session_clues"
    __table_args__ = (
        UniqueConstraint("session_column_id", "position", name="uq_assoc_session_clue_pos"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    session_column_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("association_session_columns.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    board_clue_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("association_board_clues.id", ondelete="RESTRICT"),
        nullable=False,
    )
    position: Mapped[int] = mapped_column(Integer, nullable=False)  # 1..4
    is_revealed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    session_column: Mapped["AssociationSessionColumn"] = relationship(
        back_populates="clues"
    )
    board_clue: Mapped["AssociationBoardClue"] = relationship()
