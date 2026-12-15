def test_home_loads(client):
    response = client.get("/")
    assert response.status_code == 200
    assert b"Welcome to" in response.data
