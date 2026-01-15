"""
Simple mock server for Wake-on-LAN coordination
Provides POST /wake endpoint and WebSocket broadcasting

USAGE:
------
Test the endpoints:

   a) Get server info:
      curl http://localhost:8000/

   b) Send a wake command (POST /wake):
      curl -X POST http://localhost:8000/wake \
        -H "Content-Type: application/json" \
        -d '{"mac_address": "AA:BB:CC:DD:EE:FF"}'

   c) Subscribe to wake broadcasts (WebSocket /ws):
      # Python example:
      import asyncio
      import websockets
      import json

      async def listen():
          async with websockets.connect("ws://localhost:8000/ws") as ws:
              while True:
                  message = await ws.recv()
                  data = json.loads(message)
                  print(f"Received: {data}")

      asyncio.run(listen())

      # Or use a WebSocket client tool like websocat:
      websocat ws://localhost:8000/ws

How it works:
   - Agents connect to /ws and wait for wake commands
   - When a POST request is sent to /wake with a MAC address,
     the server broadcasts the wake command to all connected agents
   - Agents receive the message and execute wake-on-lan for that MAC
"""

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from pydantic import BaseModel
from typing import List
import uvicorn
import json

app = FastAPI()

# Store active WebSocket connections
active_connections: List[WebSocket] = []


class WakeRequest(BaseModel):
    mac_address: str


@app.post("/wake")
async def wake(request: WakeRequest):
    """
    Receive wake request and broadcast to all WebSocket subscribers
    """
    wake_message = {
        "type": "wake",
        "mac_address": request.mac_address
    }

    # Broadcast to all connected WebSocket clients
    disconnected = []
    for connection in active_connections:
        try:
            await connection.send_text(json.dumps(wake_message))
        except Exception:
            disconnected.append(connection)

    # Clean up disconnected clients
    for conn in disconnected:
        active_connections.remove(conn)

    return {
        "status": "success",
        "mac_address": request.mac_address,
        "broadcasted_to": len(active_connections)
    }


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """
    WebSocket endpoint for wake-on-lan agents to subscribe
    """
    await websocket.accept()
    active_connections.append(websocket)

    try:
        # Keep connection alive and listen for any messages
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        active_connections.remove(websocket)


@app.get("/")
async def root():
    return {
        "service": "Wake-on-LAN Mock Server",
        "endpoints": {
            "POST /wake": "Send wake command with mac_address",
            "WS /ws": "Subscribe to wake broadcasts"
        },
        "active_subscribers": len(active_connections)
    }


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)