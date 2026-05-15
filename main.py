import uvicorn
from dotenv import load_dotenv
from fastapi import FastAPI

from api.api import router

load_dotenv()

app = FastAPI(title="litmus")

app.include_router(router)


if __name__ == "__main__":
    try:
        uvicorn.run("main:app", reload=True)
    except Exception as e:
        print(f"Failed to start server: {e}")
        raise
