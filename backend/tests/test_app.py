from backend.main import app


def test_api_schema_loads():
    assert app.openapi()["info"]["title"] == "Industry Desk"
