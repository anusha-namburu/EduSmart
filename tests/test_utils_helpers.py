from app.utils import paginate_items, slugify


def test_paginate_items_bounds():
    data = list(range(1, 15))
    page1 = paginate_items(data, page=1, per_page=6)
    assert page1["items"] == [1, 2, 3, 4, 5, 6]
    assert page1["total_pages"] == 3
    assert page1["has_next"] is True
    assert page1["has_prev"] is False

    page_over = paginate_items(data, page=99, per_page=6)
    assert page_over["page"] == 3
    assert page_over["items"] == [13, 14]
    assert page_over["has_next"] is False


def test_slugify_normalization():
    assert slugify("Applied Data Science & AI!") == "applied-data-science-ai"
    assert slugify("   ") == "item"
