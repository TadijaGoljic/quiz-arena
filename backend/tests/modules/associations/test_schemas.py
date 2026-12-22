import pytest
from pydantic import ValidationError

from app.modules.associations.schemas import CreateBoardRequest, GuessColumnRequest, GuessFinalRequest, RevealRequest


def _valid_board_payload() -> dict:
    columns = []
    for label in ('D', 'B', 'A', 'C'):
        columns.append(
            {
                'label': label.lower(),
                'solution': f'  Solution {label}  ',
                'accepted_solutions': ['  alt 1  ', '', '   ', 'alt\t\n2'],
                'clues': [
                    {'position': 4, 'text': '  field 4  '},
                    {'position': 2, 'text': 'field 2'},
                    {'position': 1, 'text': 'field 1'},
                    {'position': 3, 'text': 'field 3'},
                ],
            }
        )
    return {
        'final_solution': '  Final   solution  ',
        'accepted_final_solutions': [' ', '  final  ', ''],
        'columns': columns,
    }


def test_reveal_request_normalizes_column():
    req = RevealRequest(column='a', position=1)
    assert req.column == 'A'
    assert req.position == 1


@pytest.mark.parametrize('column', ['E', '0', 'AB', ''])
def test_reveal_request_rejects_invalid_column(column: str):
    with pytest.raises(ValidationError):
        RevealRequest(column=column, position=1)


def test_reveal_request_rejects_column_name_too_long():
    with pytest.raises(ValidationError):
        RevealRequest(column=' a ', position=1)


@pytest.mark.parametrize('position', [0, 5, -1])
def test_reveal_request_rejects_invalid_position(position: int):
    with pytest.raises(ValidationError):
        RevealRequest(column='A', position=position)


def test_guess_column_request_cleans_whitespace():
    req = GuessColumnRequest(column='b', guess='  break   a   leg  ')
    assert req.column == 'B'
    assert req.guess == 'break a leg'


@pytest.mark.parametrize('guess', ['', '   ', '\t\n'])
def test_guess_column_request_rejects_blank_guess(guess: str):
    with pytest.raises(ValidationError):
        GuessColumnRequest(column='A', guess=guess)


def test_guess_final_request_cleans_whitespace():
    req = GuessFinalRequest(guess='   forest   ')
    assert req.guess == 'forest'


def test_create_board_request_sorts_columns_and_clues_and_filters_empty_aliases():
    payload = _valid_board_payload()
    req = CreateBoardRequest.model_validate(payload)

    assert [col.label for col in req.columns] == ['A', 'B', 'C', 'D']
    assert [clue.position for clue in req.columns[0].clues] == [1, 2, 3, 4]
    assert req.columns[0].accepted_solutions == ['alt 1', 'alt 2']
    assert req.accepted_final_solutions == ['final']
    assert req.final_solution == 'Final solution'


def test_create_board_request_rejects_duplicate_column_labels():
    payload = _valid_board_payload()
    payload['columns'][3]['label'] = 'A'

    with pytest.raises(ValidationError):
        CreateBoardRequest.model_validate(payload)


def test_create_board_request_rejects_missing_clue_positions():
    payload = _valid_board_payload()
    payload['columns'][0]['clues'][3]['position'] = 1

    with pytest.raises(ValidationError):
        CreateBoardRequest.model_validate(payload)
