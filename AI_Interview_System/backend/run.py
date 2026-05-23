import uvicorn

if __name__ == "__main__":
    print("Launching Adaptive NLP Interview System Backend...")
    uvicorn.run("app.main:app", host="127.0.0.1", port=8000, reload=True)
