#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.12"
# dependencies = ["fastapi", "uvicorn"]
# ///
"""Example web script: a FastAPI app listening on $PORT."""

import os

import uvicorn
from fastapi import FastAPI

app = FastAPI()


@app.get("/")
def hello() -> dict[str, str]:
    return {"hello": "world"}


@app.post("/webhook")
def webhook(payload: dict) -> dict[str, int]:
    print(f"received webhook: {payload}")
    return {"received_keys": len(payload)}


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", "8080")))
