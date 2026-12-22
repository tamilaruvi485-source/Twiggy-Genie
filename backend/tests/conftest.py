import socket, threading, time, pytest, uvicorn

@pytest.fixture(scope="session")
def url():
    from app.main import app
    sock = socket.socket(); sock.bind(("127.0.0.1", 0))
    server = uvicorn.Server(uvicorn.Config(app, log_level="error"))
    t = threading.Thread(target=server.run, kwargs={"sockets": [sock]}); t.start()
    while not server.started: time.sleep(0.05)
    yield f"http://127.0.0.1:{sock.getsockname()[1]}/mcp"
    server.should_exit = True; t.join()

