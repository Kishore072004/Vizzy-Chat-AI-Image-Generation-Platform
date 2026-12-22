import io
import os
import uuid
import pytest
from PIL import Image
from fastapi.testclient import TestClient

# Isolate CI tests from production databases and external paid APIs
TEST_DB = f"test_ci_{uuid.uuid4().hex[:6]}.db"
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB}"
os.environ["SECRET_KEY"] = "ci-test-secret-key"
os.environ["STABILITY_API_KEY"] = ""

from main import app  # noqa: E402
from database import engine  # noqa: E402


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c
    engine.dispose()
    try:
        if os.path.exists(TEST_DB):
            os.remove(TEST_DB)
    except OSError:
        pass


def test_health_endpoint(client):
    res = client.get("/api/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "healthy"
    assert body["database_connected"] is True


def test_auth_and_image_to_image_pipeline(client):
    username = f"ciuser_{uuid.uuid4().hex[:6]}"
    reg = client.post(
        "/api/register",
        json={
            "username": username,
            "email": f"{username}@example.com",
            "full_name": "CI Test User",
            "password": "StrongPassword123!",
            "user_type": "home",
        },
    )
    assert reg.status_code == 200
    token = reg.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    me = client.get("/api/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["username"] == username

    # Create a small in-memory PNG to test the OpenCV image-to-image transformation
    img = Image.new("RGB", (256, 256), color=(65, 120, 210))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)

    res = client.post(
        "/api/generate/image-to-image",
        headers=headers,
        files={"file": ("sample.png", buf.getvalue(), "image/png")},
        data={"prompt": "vibrant cartoon anime style", "style": "cartoon", "user_type": "home"},
    )
    assert res.status_code == 200
    payload = res.json()
    assert payload["success"] is True
    gen_url = payload["data"]["data"]["generated"][0]
    assert gen_url.startswith("/static/generated/")

    # Clean up generated test image artifact
    local_file = gen_url.lstrip("/")
    if os.path.exists(local_file):
        os.remove(local_file)
