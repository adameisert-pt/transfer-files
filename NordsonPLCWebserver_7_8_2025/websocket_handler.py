
import json
import asyncio
import websockets
from typing import Dict, Any
from fastapi import WebSocket
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class WebSocketHandler:
    def __init__(self, plc_comm, plc_data):
        self.plc_comm = plc_comm
        self.plc_data = plc_data
        self.active_connections: Dict[str, WebSocket] = {}
        self.pulse_sent = False  # Track if pulse has been sent for current TagDoneBuzzer event

    async def connect(self, websocket: WebSocket, client_id: str):
        await websocket.accept()
        self.active_connections[client_id] = websocket
        logger.info(f"Client {client_id} connected. Active connections: {len(self.active_connections)}")
        await self.send_status_update()

    def disconnect(self, client_id: str):
        self.active_connections.pop(client_id, None)
        logger.info(f"Client {client_id} disconnected. Active connections: {len(self.active_connections)}")

    async def send_status_update(self):
        status = self.plc_comm.read_status()
        logger.debug(f"Sending status update to {len(self.active_connections)} clients: {status}")
        if not self.active_connections:
            logger.warning("No active connections to send status update")
            return
        message = {
            "type": "status_update",
            "data": status
        }
        for client_id, websocket in list(self.active_connections.items()):
            try:
                await websocket.send_json(message)
                logger.debug(f"Status update sent to client {client_id}")
            except Exception as e:
                logger.error(f"Error sending status to {client_id}: {e}")
                self.disconnect(client_id)

        '''# Check conditions for Web_StartBtn pulse
        if (status.get("TagDoneBuzzer", False) and 
            not status.get("PrinterRunning", False) and 
            not status.get("EightDoneBuzzer", False)):
            if not self.pulse_sent:
                logger.info("Conditions met: TagDoneBuzzer=True, PrinterRunning=False, EightDoneBuzzer=False. Waiting 2 seconds before sending Web_StartBtn pulse.")
                await asyncio.sleep(0.1)  # 1-second delay
                # Recheck conditions after delay
                status = self.plc_comm.read_status()
                if (status.get("TagDoneBuzzer", False) and 
                    not status.get("PrinterRunning", False) and 
                    not status.get("EightDoneBuzzer", False)):
                    logger.info("Conditions still met after 2-second delay. Sending Web_StartBtn pulse.")
                    success, result = self.plc_comm.set_start_button(pulse=True)
                    if success:
                        logger.info("Web_StartBtn pulse sent successfully")
                        self.pulse_sent = True  # Mark pulse as sent
                    else:
                        logger.error(f"Failed to send Web_StartBtn pulse: {result}")
                else:
                    logger.info("Conditions no longer met after 2-second delay. Skipping Web_StartBtn pulse.")
            else:
                logger.debug("Pulse already sent for current TagDoneBuzzer event")
        else:
            if self.pulse_sent:
                logger.debug("Resetting pulse_sent flag as conditions no longer met")
                self.pulse_sent = False  # Reset when conditions are not met'''

    async def handle_message(self, websocket: WebSocket, client_id: str, message: str):
        try:
            data = json.loads(message)
            action = data.get("action")
            value = data.get("value")
            index = data.get("index")
            logger.debug(f"Handling message from {client_id}: {data}")

            success, result = False, "Invalid action"

            if action == "pulse_start":
                success, result = self.plc_comm.set_start_button(pulse=True)
            elif action == "set_start":
                success, result = self.plc_comm.set_start_button(value=bool(value))
            elif action == "set_tag_position":
                success, result = self.plc_comm.set_tag_position(int(value))
            elif action == "set_tag_index":
                success, result = self.plc_comm.set_tag_index(int(value))
            elif action == "set_num_tags":
                success, result = self.plc_comm.set_num_tags(int(value))
            elif action == "append_tag":
                success, result = self.plc_comm.append_tag(int(value))
            elif action == "set_init_complete":
                success, result = self.plc_comm.set_init_complete(bool(value))
            elif action == "reset":
                success, result = self.plc_comm.reset_all()
            elif action == "refresh":
                success, result = True, "Refreshed"
            elif action == "upload":
                if isinstance(value, dict) and "tag_list" in value and "printed_status" in value:
                    success, result = self.plc_comm.write_tag_list(value["tag_list"], value["printed_status"])
                else:
                    success, result = False, "Invalid upload data"
            elif action == "read_tag_list":
                result = self.plc_comm.read_tag_list(int(index))
                success = result is not None
                result = result if success else "Failed to read tag list"
            elif action == "set_print_mode":
                success, result = self.plc_comm.set_print_mode(bool(value))

            response = {
                "type": "action_result",
                "action": action,
                "success": success,
                "error": result if not success else None,
                "result": result if success else None
            }
            await websocket.send_json(response)
            logger.debug(f"Sent action result to {client_id}: {response}")
            await self.send_status_update()

        except json.JSONDecodeError:
            logger.error(f"Invalid JSON from {client_id}: {message}")
        except Exception as e:
            logger.error(f"Error handling message from {client_id}: {e}")
