from tests.conftest import get_csrf_token


def test_sqli_and_csrf_protections(client):
    token = get_csrf_token(client, "/auth/login")
    sqli_login = client.post(
        "/auth/login",
        data={"csrf_token": token, "email": "' OR '1'='1", "password": "x"},
        follow_redirects=True,
    )
    assert "Invalid email address or password" in sqli_login.get_data(as_text=True)
    assert client.post("/auth/register", data={"email": "x@y.com"}).status_code == 403
    assert client.get("/courses?q=' UNION SELECT 1,2,3 --").status_code == 200
