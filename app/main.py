from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse
from fastapi.middleware.cors import CORSMiddleware
from typing import List, Dict

app = FastAPI(title="FastAPI WebSocket Chat")

# Allow all origins for simplicity; tighten in production
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class ConnectionManager:
    def __init__(self) -> None:
        self.active_connections: List[WebSocket] = []
        self.usernames: Dict[WebSocket, str] = {}

    async def connect(self, websocket: WebSocket, username: str) -> None:
        await websocket.accept()
        self.active_connections.append(websocket)
        self.usernames[websocket] = username
        await self.broadcast({"type": "system", "message": f"{username} joined."})

    def disconnect(self, websocket: WebSocket) -> None:
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)
        username = self.usernames.pop(websocket, "Someone")
        return username

    async def send_personal_message(self, message: dict, websocket: WebSocket) -> None:
        await websocket.send_json(message)

    async def broadcast(self, message: dict) -> None:
        # Copy to avoid mutation during iteration
        for connection in list(self.active_connections):
            try:
                await connection.send_json(message)
            except Exception:
                # Best-effort; if a send fails, remove the connection
                if connection in self.active_connections:
                    self.active_connections.remove(connection)
                self.usernames.pop(connection, None)


manager = ConnectionManager()


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}


@app.get("/")
async def get() -> HTMLResponse:
    return HTMLResponse(
        content=(
            """
<!DOCTYPE html>
<html lang=\"en\">
<head>
  <meta charset=\"UTF-8\" />
  <meta name=\"viewport\" content=\"width=device-width, initial-scale=1.0\" />
  <title>FastAPI WebSocket Chat</title>
  <style>
    :root { color-scheme: light dark; }
    body { font-family: system-ui, -apple-system, Segoe UI, Roboto, Ubuntu, Cantarell, Noto Sans, Helvetica, Arial, \"Apple Color Emoji\", \"Segoe UI Emoji\"; margin: 0; padding: 0; }
    .container { max-width: 720px; margin: 0 auto; padding: 16px; }
    header { padding: 16px 0; }
    #messages { border: 1px solid #8883; border-radius: 8px; padding: 12px; height: 50vh; overflow: auto; background: #0001; backdrop-filter: blur(2px); }
    .sys { color: #888; font-style: italic; }
    .me { color: #0a7; }
    .other { color: #08c; }
    form { display: flex; gap: 8px; margin-top: 12px; }
    input, button { font-size: 1rem; padding: 8px 12px; }
    input[type=text] { flex: 1; }
    .row { display: flex; gap: 8px; }
  </style>
</head>
<body>
  <div class=\"container\">
    <header>
      <h1>FastAPI WebSocket Chat</h1>
      <p>Open this page in multiple tabs to test.</p>
    </header>

    <div class=\"row\">
      <input id=\"username\" type=\"text\" placeholder=\"Enter a username\" />
      <button id=\"connectBtn\">Connect</button>
      <button id=\"disconnectBtn\" disabled>Disconnect</button>
    </div>

    <div id=\"messages\"></div>

    <form id=\"chatForm\">
      <input id=\"messageText\" type=\"text\" placeholder=\"Type a message...\" disabled />
      <button id=\"sendBtn\" disabled>Send</button>
    </form>
  </div>
<script>
  let ws = null;
  let username = null;

  const messagesEl = document.getElementById('messages');
  const messageTextEl = document.getElementById('messageText');
  const sendBtn = document.getElementById('sendBtn');
  const formEl = document.getElementById('chatForm');
  const usernameEl = document.getElementById('username');
  const connectBtn = document.getElementById('connectBtn');
  const disconnectBtn = document.getElementById('disconnectBtn');

  function addMessage(cls, text) {
    const div = document.createElement('div');
    div.className = cls;
    div.textContent = text;
    messagesEl.appendChild(div);
    messagesEl.scrollTop = messagesEl.scrollHeight;
  }

  function setConnectedState(connected) {
    usernameEl.disabled = connected;
    connectBtn.disabled = connected;
    disconnectBtn.disabled = !connected;
    messageTextEl.disabled = !connected;
    sendBtn.disabled = !connected;
  }

  connectBtn.addEventListener('click', () => {
    const name = usernameEl.value.trim() || `guest-${Math.floor(Math.random()*1000)}`;
    username = name;
    const protocol = location.protocol === 'https:' ? 'wss' : 'ws';
    const url = `${protocol}://${location.host}/ws?username=${encodeURIComponent(name)}`;
    ws = new WebSocket(url);
    ws.onopen = () => {
      setConnectedState(true);
      addMessage('sys', `Connected as ${name}`);
    };
    ws.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data);
        if (data.type === 'system') {
          addMessage('sys', data.message);
        } else if (data.type === 'chat') {
          const cls = data.username === username ? 'me' : 'other';
          addMessage(cls, `${data.username}: ${data.message}`);
        }
      } catch (e) {
        addMessage('sys', event.data);
      }
    };
    ws.onclose = () => {
      addMessage('sys', 'Disconnected.');
      setConnectedState(false);
    };
    ws.onerror = (err) => {
      addMessage('sys', 'WebSocket error. See console.');
      console.error(err);
    };
  });

  disconnectBtn.addEventListener('click', () => {
    if (ws) ws.close();
  });

  formEl.addEventListener('submit', (e) => {
    e.preventDefault();
    if (!ws || ws.readyState !== WebSocket.OPEN) return;
    const text = messageTextEl.value.trim();
    if (!text) return;
    ws.send(JSON.stringify({ type: 'chat', message: text }));
    messageTextEl.value = '';
  });
</script>
</body>
</html>
            """
        )
    )


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket, username: str = "guest") -> None:
    await manager.connect(websocket, username=username)
    try:
        while True:
            data = await websocket.receive_text()
            try:
                payload = None
                if data.startswith("{"):
                    # Expect JSON { type, message }
                    import json
                    payload = json.loads(data)
                else:
                    payload = {"type": "chat", "message": data}
            except Exception:
                payload = {"type": "chat", "message": data}

            if payload.get("type") == "chat":
                await manager.broadcast({
                    "type": "chat",
                    "username": manager.usernames.get(websocket, username),
                    "message": payload.get("message", ""),
                })
            else:
                await manager.send_personal_message({"type": "system", "message": "Unknown message type."}, websocket)
    except WebSocketDisconnect:
        left_user = manager.disconnect(websocket)
        await manager.broadcast({"type": "system", "message": f"{left_user} left."})
