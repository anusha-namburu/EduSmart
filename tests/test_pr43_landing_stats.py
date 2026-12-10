def test_landing_page_renders_categories_and_testimonials(client):
    resp = client.get("/")
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    assert "Data Science &amp; AI" in html or "Data Science & AI" in html
    assert "Student Testimonials" in html
    assert "Active Students" in html
