from flask import Flask, request
from pydantic import ValidationError
from service import Query, failure, run

app = Flask(__name__)


@app.post("/api")
def api():
    try:
        q = Query.model_validate(request.get_json(silent=True))
    except ValidationError:
        return failure("INVALID_REQUEST"), 422
    return run(q)


if __name__ == "__main__":
    from waitress import serve
    serve(app, host="0.0.0.0", port=5000)
