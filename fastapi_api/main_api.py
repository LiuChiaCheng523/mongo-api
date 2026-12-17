from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from service import Query, failure, run

app = FastAPI(title="PCB Strip Yield")


@app.exception_handler(RequestValidationError)
async def invalid(request, exc):
    return JSONResponse(failure("INVALID_REQUEST"), status_code=422)


@app.post("/api")
def api(q: Query):
    body, status = run(q)
    return JSONResponse(body, status_code=status)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=5000)
