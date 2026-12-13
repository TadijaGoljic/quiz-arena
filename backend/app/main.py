from fastapi import FastAPI

app = FastAPI(
    title='Quiz Arena API',
    description='Backend API for Quiz Arena',
    version='1.0.0',
)


@app.get('/health')
async def health() -> dict[str, str]:
    return {
        'status': 'ok',
        'service': 'Quiz Arena API',
    }
