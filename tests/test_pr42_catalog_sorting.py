def test_catalog_sorting_and_category_filter(client):
    for sort_mode in ("popular", "rating", "newest"):
        resp = client.get(f"/courses?sort={sort_mode}")
        assert resp.status_code == 200

    cat_resp = client.get("/courses?category=data-science-ai")
    assert cat_resp.status_code == 200
    html = cat_resp.get_data(as_text=True)
    assert "Applied Data Science with Python" in html
    assert "Python Foundations for Problem Solving" not in html
