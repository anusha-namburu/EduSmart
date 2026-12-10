def test_api_search_case_insensitive_and_excludes_pending(client):
    resp_upper = client.get("/api/courses/search?q=PYTHON")
    assert resp_upper.status_code == 200
    data = resp_upper.get_json()
    assert data["count"] >= 2

    resp_pending = client.get("/api/courses/search?q=Zero-Trust")
    assert resp_pending.status_code == 200
    assert resp_pending.get_json()["count"] == 0

    resp_empty = client.get("/api/courses/search")
    assert resp_empty.status_code == 200
    assert resp_empty.get_json()["count"] == 9
