
import asyncio
import websockets


async def test_websocket():
    uri = "ws://127.0.0.1:8000/ws/events"

    try:
        async with websockets.connect(uri) as websocket:
            print("WebSocket connected successfully!")
            print("Waiting for Redis events...")

            while True:
                message = await websocket.recv()
                print("Received event:", message)

    except websockets.exceptions.ConnectionClosed:
        print("WebSocket connection closed.")

    except Exception as error:
        print("WebSocket connection failed:", error)


if __name__ == "__main__":
    asyncio.run(test_websocket())
