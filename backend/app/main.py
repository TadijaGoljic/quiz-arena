from fastapi import FastAPI

from app.modules.identity.router import router as identity_router

app = FastAPI(
    title='Quiz Arena API',
    description='Backend API for Quiz Arena',
    version='1.0.0',
)

app.include_router(identity_router)


@app.get('/health')
async def health() -> dict[str, str]:
    return {
        'status': 'ok',
        'service': 'Quiz Arena API',
    }
