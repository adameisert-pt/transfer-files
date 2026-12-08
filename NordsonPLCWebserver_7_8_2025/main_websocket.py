import sys
import traceback
import logging
from fastapi import FastAPI, WebSocket, UploadFile, File
from fastapi.responses import HTMLResponse
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
import asyncio
import uvicorn
from typing import Optional
from config import CORS_ORIGINS
from data_loader import DataLoader

try:
    from plc_comm import PLCComm
    from data_models import PLCData
    from websocket_handler import WebSocketHandler
except ImportError as e:
    print(f"Import error: {e}")
    sys.exit(1)

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

try:
    plc_data = PLCData()
    plc_comm = PLCComm("192.168.1.100/0", plc_data)
    websocket_handler = WebSocketHandler(plc_comm, plc_data)
except Exception as e:
    logger.error(f"Initialization error: {e}\n{traceback.format_exc()}")
    sys.exit(1)

async def update_status_background():
    logger.debug("Starting status update background task")
    while True:
        try:
            logger.debug("Attempting to send status update")
            await websocket_handler.send_status_update()
            logger.debug("Status update sent successfully")
        except Exception as e:
            logger.error(f"Error in status update: {e}\n{traceback.format_exc()}")
        await asyncio.sleep(0.2)

@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting application, connecting to PLC")
    if not plc_comm.connect():
        logger.error("Failed to initialize PLC connection on startup")
    task = asyncio.create_task(update_status_background())
    yield
    logger.info("Shutting down application, closing PLC connection")
    plc_comm.close()
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        logger.debug("Status update task cancelled")

app.lifespan = lifespan

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket, client_id: Optional[str] = "default_client"):
    logger.debug(f"WebSocket connection attempt for client {client_id}")
    try:
        await websocket_handler.connect(websocket, client_id)
        while True:
            message = await websocket.receive_text()
            logger.debug(f"Received message from {client_id}: {message}")
            await websocket_handler.handle_message(websocket, client_id, message)
    except Exception as e:
        logger.error(f"WebSocket error for {client_id}: {e}\n{traceback.format_exc()}")
    finally:
        websocket_handler.disconnect(client_id)

@app.post("/upload")
async def upload_csv(file: UploadFile = File(...)):
    logger.debug("Received CSV upload request")
    try:
        # Call reset_all before processing the CSV
        success, result = plc_comm.reset_all()
        if not success:
            logger.error(f"Failed to reset system before CSV upload: {result}")
            return {"success": False, "message": f"Failed to reset system: {result}"}
        logger.debug("System reset completed successfully")

        # Wait 0.2 seconds after reset
        await asyncio.sleep(1)
        logger.debug("Waited 0.2 seconds after reset")

        # Proceed with CSV parsing and writing
        content = await file.read()
        tag_list, printed_status = DataLoader.parse_csv(content)
        success, result = plc_comm.write_tag_list(tag_list, printed_status)
        logger.debug(f"CSV upload result: success={success}, message={result}")
        return {"success": success, "message": result}
    except Exception as e:
        logger.error(f"Error uploading CSV: {e}")
        return {"success": False, "message": str(e)}

@app.get("/")
async def serve_index():
    logger.debug("Serving 3.html")
    try:
        with open("3.html", "r") as f:
            html_content = f.read()
        return HTMLResponse(content=html_content)
    except FileNotFoundError:
        logger.error("3.html not found")
        return HTMLResponse(content="Error: 3.html not found", status_code=404)

if __name__ == "__main__":
    logger.info("Starting FastAPI server with Uvicorn")
    try:
        uvicorn.run(app, host="0.0.0.0", port=8000)
    except Exception as e:
        logger.error(f"Failed to start server: {e}\n{traceback.format_exc()}")
        sys.exit(1)