import os

import uvicorn
from dotenv import load_dotenv
from fastapi import FastAPI

from api.api import router

load_dotenv()

app = FastAPI(title="litmus")

app.include_router(router)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8000))
    try:
        uvicorn.run("main:app", host="0.0.0.0", port=port)
    except Exception as e:
        print(f"Failed to start server: {e}")
        raise
