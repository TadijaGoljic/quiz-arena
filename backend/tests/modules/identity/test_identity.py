import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_register_success(client: AsyncClient) -> None:
    response = await client.post(
        url='/auth/register',
        json={
            'username': 'QuizMaster',
            'email': 'master@quiz.com',
            'password': 'QuizMaster123!',
        }
    )

    assert response.status_code == 201
    data = response.json()
    assert 'access_token' in data
    assert data['token_type'] == 'bearer'
    assert data['user']['username'] == 'QuizMaster'
    assert data['user']['email'] == 'master@quiz.com'
    assert data['user']['is_active'] is True
    assert 'hashed_password' not in data['user']


@pytest.mark.asyncio
async def test_register_duplicate_email_returns_409(client: AsyncClient) -> None:
    first = await client.post(
        url='/auth/register',
        json={
            'username': 'QuizMaster1',
            'email': 'master@quiz.com',
            'password': 'QuizMaster123!',
        }
    )
    assert first.status_code == 201

    second = await client.post(
        url='/auth/register',
        json={
            'username': 'QuizMaster2',
            'email': 'master@quiz.com',
            'password': 'QuizMaster123!',
        },
    )
    assert second.status_code == 409
    assert 'email' in second.json()['detail'].lower()


@pytest.mark.asyncio
async def test_register_duplicate_username_returns_409(client: AsyncClient) -> None:
    first = await client.post(
        url='/auth/register',
        json={
            'username': 'QuizMaster',
            'email': 'master1@quiz.com',
            'password': 'QuizMaster123!',
        }
    )
    assert first.status_code == 201

    second = await client.post(
        url='/auth/register',
        json={
            'username': 'QuizMaster',
            'email': 'master2@example.com',
            'password': 'QuizMaster123!',
        },
    )
    assert second.status_code == 409
    assert 'username' in second.json()['detail'].lower()


@pytest.mark.asyncio
async def test_login_success_and_wrong_password(client: AsyncClient) -> None:
    await client.post(
        url='/auth/register',
        json={
            'username': 'QuizMaster',
            'email': 'master@quiz.com',
            'password': 'QuizMaster123!',
        }
    )

    ok_response = await client.post(
        url='/auth/login',
        json={
            'email': 'master@quiz.com',
            'password': 'QuizMaster123!',
        },
    )
    assert ok_response.status_code == 200
    assert 'access_token' in ok_response.json()

    bad_response = await client.post(
        url='/auth/login',
        json={
            'email': 'master@quiz.com',
            'password': 'WrongPassword123!',
        },
    )
    assert bad_response.status_code == 401


@pytest.mark.asyncio
async def test_me_requires_token_and_accepts_valid_token(client: AsyncClient) -> None:
    no_token = await client.get('/auth/me')
    assert no_token.status_code == 401

    invalid_token = await client.get(
        url='/auth/me',
        headers={
            'Authorization': 'Bearer invalid token'
        },
    )
    assert invalid_token.status_code == 401

    register = await client.post(
        url='/auth/register',
        json={
            'username': 'QuizMaster',
            'email': 'master@quiz.com',
            'password': 'QuizMaster123!',
        },
    )
    access_token = register.json()['access_token']

    me_response = await client.get(
        url='/auth/me',
        headers={
            'Authorization': f'Bearer {access_token}'
        },
    )
    assert me_response.status_code == 200
    assert me_response.json()['username'] == 'QuizMaster'
    assert me_response.json()['email'] == 'master@quiz.com'
