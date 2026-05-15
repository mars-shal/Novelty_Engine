import os

import uvicorn
from dotenv import load_dotenv
from fastapi import FastAPI

from api.api import router

load_dotenv()

app = FastAPI(title="litmus")

app.include_router(router)


def main() -> None:
    port = int(os.environ.get("PORT", 8000))
    uvicorn.run("main:app", host="0.0.0.0", port=port)


if __name__ == "__main__":
    main()
