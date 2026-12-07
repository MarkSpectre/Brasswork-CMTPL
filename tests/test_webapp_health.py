"""Phase 0 webapp smoke tests."""

from __future__ import annotations

from webapp.app import create_app


def test_health_endpoint():
    client = create_app().test_client()

    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.get_json() == {"status": "ok", "version": "0.1.0"}


def test_meta_endpoint_reports_output():
    client = create_app().test_client()

    response = client.get("/api/meta")

    assert response.status_code == 200
    body = response.get_json()
    assert body["status"] == "ok"
    assert "output_dir" in body
    assert "counts" in body
