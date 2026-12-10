import logging
import time
from typing import Optional
from pycomm3 import LogixDriver

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def with_timeout(timeout=60.0, max_retries=3):
    def decorator(func):
        def wrapper(*args, **kwargs):
            for attempt in range(max_retries + 1):
                try:
                    result = func(*args, **kwargs)
                    if func.__name__ != "read_status":
                        logger.info(f"Operation {func.__name__} succeeded on attempt {attempt + 1}")
                    return result
                except TimeoutError:
                    logger.error(f"Operation {func.__name__} timed out after {timeout} seconds on attempt {attempt + 1}")
                    if attempt < max_retries:
                        time.sleep(2)
                        continue
                    logger.error(f"Operation {func.__name__} failed after {max_retries + 1} attempts")
                    raise Exception(f"Operation {func.__name__} timed out after {max_retries + 1} attempts")
                except Exception as e:
                    logger.error(f"Operation {func.__name__} failed on attempt {attempt + 1}: {str(e)}")
                    if attempt < max_retries:
                        time.sleep(2)
                        continue
                    raise
        return wrapper
    return decorator

class PLCComm:
    def __init__(self, ip: str, plc_data):
        self.ip = ip
        self.plc_data = plc_data
        self.plc: Optional[LogixDriver] = None
        self.connect()  # Initialize connection on startup

    def connect(self):
        """Initialize and connect to the PLC without retries."""
        try:
            if self.plc:
                self.plc.close()
            self.plc = LogixDriver(self.ip)
            self.plc.open()
            logger.info(f"Successfully connected to PLC at {self.ip}")
            # Verify connection
            value = self.plc.read('_IO_EM_DI_01')
            if value is not None and value.error is None:
                logger.info("PLC connection verified")
                return True
            else:
                logger.error(f"Failed to verify connection: {value.error if value else 'No response'}")
                self.plc.close()
                self.plc = None
                return False
        except Exception as e:
            logger.error(f"Failed to connect to PLC: {str(e)}")
            self.plc = None
            return False

    def close(self):
        """Close the PLC connection."""
        if self.plc:
            try:
                self.plc.close()
                logger.info("PLC connection closed")
            except Exception as e:
                logger.error(f"Error closing PLC connection: {str(e)}")
            finally:
                self.plc = None

    def _set_update_flag(self):
        """Set Web_UpdateFlag to True after PLC writes."""
        if not self.plc:
            logger.error("No active PLC connection")
            return False
        success = self.plc.write("Web_UpdateFlag", True)
        if success:
            logger.info("Successfully set Web_UpdateFlag to True")
        else:
            logger.error("Failed to set Web_UpdateFlag")
        return success

    @with_timeout()
    def ensure_full_control(self):
        logger.info("Ensuring full control...")
        try:
            if not self.plc or not self.plc.connected:
                logger.error("No active PLC connection, attempting to reconnect")
                if not self.connect():
                    return False
            success = self.plc.write("Web_FullControl", True)
            if not success:
                logger.error("Failed to set Web_FullControl")
                return False
            if not self._set_update_flag():
                return False
            logger.info("Wrote True to Web_FullControl")
            return True
        except Exception as e:
            logger.exception(f"Error setting Web_FullControl: {str(e)}")
            return False

    @with_timeout()
    def read_status(self):
        status = {
            "PrinterRunning": False,
            "TagPosition": 0,
            "TagIndex": 0,
            "TagDoneBuzzer": False,
            "EightDoneBuzzer": False,
            "LaserPower": False,
            "NumTags": 0,
            "FullControl": False,
            "PrintedStatus": [],
            "Web_TagPositions": [],
            "print_mode": False,
            "tag_list": [],
            "Bit1": False,
            "Bit2": False,
            "Bit3": False,
            "Bit4": False,
            "PositionBit0": False,
            "PositionBit1": False,
            "PositionBit2": False,
            "Web_InitComplete": False,
            "Web_EightIndex": 0,
            "LaserMode": False  # Added for condition check
        }
        try:
            if not self.plc or not self.plc.connected:
                logger.error("No active PLC connection, attempting to reconnect")
                if not self.connect():
                    raise Exception("Failed to reconnect to PLC")

            # Read Web_EightIndex
            eight_index = 0
            try:
                value = self.plc.read('Web_EightIndex')
                if value is not None and value.error is None:
                    eight_index = value.value
                    status["Web_EightIndex"] = eight_index
                    logger.debug(f"Read Web_EightIndex: {value.value}")
                else:
                    logger.error(f"Failed to read Web_EightIndex: {value.error if value else 'No response'}")
            except Exception as e:
                logger.error(f"Error reading Web_EightIndex: {str(e)}")

            # Read other PLC tags with individual error handling
            tag_mappings = {
                '_IO_EM_DI_01': ('PrinterRunning', bool),
                'TagDoneBuzzer': ('TagDoneBuzzer', bool),
                '_IO_P1_DO_03': ('LaserPower', bool),
                '_IO_P1_DO_02': ('EightDoneBuzzer', bool),
                '_IO_EM_DO_00': ('Bit1', bool),
                '_IO_EM_DO_01': ('Bit2', bool),
                '_IO_EM_DO_02': ('Bit3', bool),
                '_IO_EM_DO_03': ('Bit4', bool),
                '_IO_EM_DO_04': ('PositionBit0', bool),
                '_IO_EM_DO_05': ('PositionBit1', bool),
                '_IO_EM_DO_06': ('PositionBit2', bool),
                'Web_InitComplete': ('Web_InitComplete', bool),
                'Web_TagPosition': ('TagPosition', int),
                'Web_TagIndex': ('TagIndex', int),
                'Web_NumTags': ('NumTags', int),
                'Web_FullControl': ('FullControl', bool),
                '_IO_EM_DI_11': ('LaserMode', bool)  # Added for condition check
            }

            for tag_name, (status_key, type_cast) in tag_mappings.items():
                try:
                    value = self.plc.read(tag_name)
                    if value is not None and value.error is None:
                        status[status_key] = type_cast(value.value)
                        logger.debug(f"Read {tag_name}: {value.value}")
                    else:
                        logger.error(f"Failed to read {tag_name}: {value.error if value else 'No response'}")
                except Exception as e:
                    logger.error(f"Error reading {tag_name}: {str(e)}")

            num_tags = status.get("NumTags", 0)
            logger.debug(f"Processing status for {num_tags} tags, Web_EightIndex={eight_index}, LaserMode={status['LaserMode']}")

            # Initialize status lists to correct size
            status["tag_list"] = [0] * min(num_tags, 1999)
            status["PrintedStatus"] = [0] * min(num_tags, 1999)
            
            # Read Web_TagList only if LaserMode is True, fallback to Web_EightIndex window
            if status["LaserMode"]:
                logger.debug(f"Attempting to read Web_TagList[0:{min(num_tags, 1999)-1}] due to LaserMode=True")
                read_success = True
                for i in range(min(num_tags, 1999)):
                    try:
                        value = self.plc.read(f"Web_TagList[{i}]")
                        if value is not None and value.error is None:
                            status["tag_list"][i] = value.value
                            logger.debug(f"Read Web_TagList[{i}]: {value.value}")
                        else:
                            logger.error(f"Failed to read Web_TagList[{i}]: {value.error if value else 'No response'}")
                            read_success = False
                    except Exception as e:
                        logger.error(f"Error reading Web_TagList[{i}]: {str(e)}")
                        read_success = False
                if not read_success:
                    # Fallback: read only Web_EightIndex window
                    logger.warning(f"Full Web_TagList read failed, reading Web_TagList[{eight_index}:{min(eight_index+8, num_tags, 1999)-1}]")
                    for i in range(eight_index, min(eight_index + 8, num_tags, 1999)):
                        try:
                            value = self.plc.read(f"Web_TagList[{i}]")
                            if value is not None and value.error is None:
                                status["tag_list"][i] = value.value
                                logger.debug(f"Read Web_TagList[{i}]: {value.value}")
                            else:
                                logger.error(f"Failed to read Web_TagList[{i}]: {value.error if value else 'No response'}")
                        except Exception as e:
                            logger.error(f"Error reading Web_TagList[{i}]: {str(e)}")
            else:
                status["tag_list"] = (self.plc_data.tag_list[:min(num_tags, 1999)] + 
                                    [0] * max(0, min(num_tags, 1999) - len(self.plc_data.tag_list)))
                logger.debug(f"Using cached Web_TagList: {len(status['tag_list'])} elements")

            # Read Web_PrintedStatus for range [0:Web_EightIndex + 7], skipping printed tags
            if num_tags > 0:
                end_index = min(eight_index + 8, num_tags, 1999)
                status["PrintedStatus"] = (self.plc_data.printed_status[:min(num_tags, 1999)] + 
                                        [0] * max(0, min(num_tags, 1999) - len(self.plc_data.printed_status)))
                for i in range(end_index):
                    if status["PrintedStatus"][i] == 1:
                        logger.debug(f"Skipping Web_PrintedStatus[{i}] as it is already printed")
                        continue
                    try:
                        value = self.plc.read(f"Web_PrintedStatus[{i}]")
                        if value is not None and value.error is None:
                            status["PrintedStatus"][i] = value.value
                            logger.debug(f"Read Web_PrintedStatus[{i}]: {value.value}")
                        else:
                            logger.error(f"Failed to read Web_PrintedStatus[{i}]: {value.error if value else 'No response'}")
                    except Exception as e:
                        logger.error(f"Error reading Web_PrintedStatus[{i}]: {str(e)}")

            # Update Web_TagPositions based on Web_EightIndex
            if eight_index < 0 or eight_index > max(0, num_tags):
                logger.warning(f"Web_EightIndex {eight_index} out of bounds, setting to 0")
                eight_index = 0

            for i in range(8):
                tag_index = eight_index + i if not self.plc_data.print_mode else i % 4
                if tag_index < num_tags:
                    try:
                        value = self.plc.read(f"Web_TagList[{tag_index}]")
                        if value is not None and value.error is None:
                            status["Web_TagPositions"].append(value.value)
                            logger.debug(f"Read Web_TagList[{tag_index}] for Web_TagPositions[{i}]: {value.value}")
                        else:
                            status["Web_TagPositions"].append(status["tag_list"][tag_index] if tag_index < len(status["tag_list"]) else 0)
                            logger.error(f"Failed to read Web_TagList[{tag_index}]: {value.error if value else 'No response'}")
                    except Exception as e:
                        status["Web_TagPositions"].append(status["tag_list"][tag_index] if tag_index < len(status["tag_list"]) else 0)
                        logger.error(f"Error reading Web_TagList[{tag_index}]: {str(e)}")
                else:
                    status["Web_TagPositions"].append(0)
                    logger.debug(f"Web_TagPositions[{i}] set to 0 as tag_index {tag_index} exceeds num_tags {num_tags}")

            self.plc_data.tag_list = status["tag_list"]
            self.plc_data.num_tags = num_tags
            self.plc_data.printed_status = status["PrintedStatus"]
            status["print_mode"] = self.plc_data.print_mode
            logger.debug(f"Read status completed: {len(status['PrintedStatus'])} PrintedStatus entries, print_mode={status['print_mode']}")
            return status
        except Exception as e:
            logger.exception(f"Error reading PLC tags: {e}")
            logger.warning("Returning mock status data")
            self.plc_data.status.update({
                "PrinterRunning": False,
                "TagPosition": 0,
                "TagIndex": 0,
                "TagDoneBuzzer": False,
                "EightDoneBuzzer": False,
                "LaserPower": False,
                "NumTags": self.plc_data.num_tags,
                "FullControl": False,
                "PrintedStatus": self.plc_data.printed_status or [0] * min(self.plc_data.num_tags, 1999),
                "Web_TagPositions": self.plc_data.tag_list[:8] if not self.plc_data.print_mode else (self.plc_data.tag_list[:4] + self.plc_data.tag_list[:4]) if self.plc_data.tag_list else [0] * 8,
                "print_mode": self.plc_data.print_mode,
                "tag_list": self.plc_data.tag_list or [0] * min(self.plc_data.num_tags, 1999),
                "Bit1": False,
                "Bit2": False,
                "Bit3": False,
                "Bit4": False,
                "PositionBit0": False,
                "PositionBit1": False,
                "PositionBit2": False,
                "Web_InitComplete": False,
                "Web_EightIndex": 0,
                "LaserMode": False
            })
            return self.plc_data.status

    @with_timeout()
    def set_start_button(self, value: bool = True, pulse: bool = False):
        logger.info("Setting Web_StartBtn...")
        try:
            if not self.plc or not self.plc.connected:
                logger.error("No active PLC connection, attempting to reconnect")
                if not self.connect():
                    return False, "Failed to reconnect to PLC"
            if pulse:
                tag_name = "Web_StartBtn"
                success = self.plc.write(tag_name, True)
                if not success:
                    logger.error(f"Failed to write {tag_name} with value True")
                    return False, f"Failed to write {tag_name} with value True"
                logger.info(f"Wrote True to {tag_name}")
                time.sleep(0.3)
                success = self.plc.write(tag_name, False)
                if not success:
                    logger.error(f"Failed to write {tag_name} with value False")
                    return False, f"Failed to write {tag_name} with value False"
                logger.info(f"Wrote False to {tag_name}")
                logger.info("Successfully sent 300ms pulse to Web_StartBtn")
            else:
                tag_name = "Web_StartBtn"
                success = self.plc.write(tag_name, value)
                if not success:
                    logger.error(f"Failed to write {tag_name} with value {value}")
                    return False, f"Failed to write {tag_name}"
                logger.info(f"Wrote {value} to {tag_name}")
                logger.info("Successfully set Web_StartBtn")
            if not self._set_update_flag():
                return False, "Failed to set Web_UpdateFlag"
            return True, "Success"
        except Exception as e:
            logger.exception(f"Error writing to PLC in set_start_button: {str(e)}")
            return False, f"PLC write error: {str(e)}"

    @with_timeout()
    def write_tag_list(self, tag_list: list[int], printed_status: list[bool]):
        logger.info("Writing tag list to PLC...")
        try:
            if not self.plc or not self.plc.connected:
                logger.error("No active PLC connection, attempting to reconnect")
                if not self.connect():
                    return False, "Failed to reconnect to PLC"
            tag_name = "Web_NumTags"
            success = self.plc.write(tag_name, len(tag_list))
            if not success:
                logger.error(f"Failed to write {tag_name} with value {len(tag_list)}")
                return False, f"Failed to write {tag_name}"
            logger.info(f"Wrote {len(tag_list)} to {tag_name}")

            for i, value in enumerate(tag_list):
                tag_name = f"Web_TagList[{i}]"
                success = self.plc.write(tag_name, value)
                if not success:
                    logger.error(f"Failed to write {tag_name} with value {value}")
                    return False, f"Failed to write {tag_name}"
                logger.info(f"Wrote {value} to {tag_name}")

            for i, value in enumerate(printed_status):
                tag_name = f"Web_PrintedStatus[{i}]"
                int_value = 1 if value else 0
                success = self.plc.write(tag_name, int_value)
                if not success:
                    logger.error(f"Failed to write {tag_name} with value {int_value}")
                    return False, f"Failed to write {tag_name}"
                logger.info(f"Wrote {int_value} to {tag_name}")

            if self.plc_data.print_mode:
                for i in range(min(4, len(tag_list))):
                    tag_value = tag_list[i]
                    tag_name1 = f"Web_TagPositions[{i}]"
                    tag_name2 = f"Web_TagPositions[{i + 4}]"
                    success1 = self.plc.write(tag_name1, tag_value)
                    success2 = self.plc.write(tag_name2, tag_value)
                    if not (success1 and success2):
                        logger.error(f"Failed to write {tag_name1} or {tag_name2} with value {tag_value}")
                        return False, f"Failed to write {tag_name1} or {tag_name2}"
                    logger.info(f"Wrote {tag_value} to {tag_name1} and {tag_name2}")
                for i in range(len(tag_list), 4):
                    tag_name1 = f"Web_TagPositions[{i}]"
                    tag_name2 = f"Web_TagPositions[{i + 4}]"
                    success1 = self.plc.write(tag_name1, 0)
                    success2 = self.plc.write(tag_name2, 0)
                    if not (success1 and success2):
                        logger.error(f"Failed to write {tag_name1} or {tag_name2} with value 0")
                        return False, f"Failed to write {tag_name1} or {tag_name2}"
                    logger.info(f"Wrote 0 to {tag_name1} and {tag_name2}")
            else:
                for i in range(min(8, len(tag_list))):
                    tag_name = f"Web_TagPositions[{i}]"
                    success = self.plc.write(tag_name, tag_list[i])
                    if not success:
                        logger.error(f"Failed to write {tag_name} with value {tag_list[i]}")
                        return False, f"Failed to write {tag_name}"
                    logger.info(f"Wrote {tag_list[i]} to {tag_name}")
                for i in range(len(tag_list), 8):
                    tag_name = f"Web_TagPositions[{i}]"
                    success = self.plc.write(tag_name, 0)
                    if not success:
                        logger.error(f"Failed to write {tag_name} with value 0")
                        return False, f"Failed to write {tag_name}"
                    logger.info(f"Wrote 0 to {tag_name}")

            if not self._set_update_flag():
                return False, "Failed to set Web_UpdateFlag"

            # Update cached data
            self.plc_data.tag_list = tag_list[:min(len(tag_list), 1999)] + [0] * max(0, 1999 - len(tag_list))
            self.plc_data.printed_status = [1 if v else 0 for v in printed_status[:min(len(printed_status), 1999)]] + [0] * max(0, 1999 - len(printed_status))
            self.plc_data.num_tags = len(tag_list)
            
            logger.info("Successfully wrote tag list and printed status")
            return True, "Success"
        except Exception as e:
            logger.exception(f"Error writing to PLC: {str(e)}")
            return False, f"PLC write error: {str(e)}"

    @with_timeout()
    def append_tag(self, tag_value: int):
        logger.info(f"Appending tag {tag_value} to PLC...")
        try:
            if not self.plc or not self.plc.connected:
                logger.error("No active PLC connection, attempting to reconnect")
                if not self.connect():
                    return False, "Failed to reconnect to PLC"
            current_num_tags = self.plc.read("Web_NumTags").value if self.plc.read("Web_NumTags") and self.plc.read("Web_NumTags").error is None else 0
            if current_num_tags >= 1999:
                logger.error("Cannot append tag: Maximum limit of 1999 tags reached")
                return False, "Maximum tag limit reached"

            new_num_tags = current_num_tags + 1
            tag_name = "Web_NumTags"
            success = self.plc.write(tag_name, new_num_tags)
            if not success:
                logger.error(f"Failed to write {tag_name} with value {new_num_tags}")
                return False, f"Failed to write {tag_name}"
            logger.info(f"Wrote {new_num_tags} to {tag_name}")

            tag_name = f"Web_TagList[{current_num_tags}]"
            success = self.plc.write(tag_name, tag_value)
            if not success:
                logger.error(f"Failed to write {tag_name} with value {tag_value}")
                return False, f"Failed to write {tag_name}"
            logger.info(f"Wrote {tag_value} to {tag_name}")

            tag_name = f"Web_PrintedStatus[{current_num_tags}]"
            success = self.plc.write(tag_name, 0)
            if not success:
                logger.error(f"Failed to write {tag_name} with value 0")
                return False, f"Failed to write {tag_name}"
            logger.info(f"Wrote 0 to {tag_name}")

            current_positions = [self.plc.read(f"Web_TagPositions[{i}]").value if self.plc.read(f"Web_TagPositions[{i}]") and self.plc.read(f"Web_TagPositions[{i}]").error is None else 0 for i in range(8)]
            tag_list = self.plc_data.tag_list[:current_num_tags] + [tag_value]
            if self.plc_data.print_mode:
                expected_positions = [tag_list[i] if i < min(4, len(tag_list)) else 0 for i in range(4)] + [tag_list[i - 4] if i - 4 < min(4, len(tag_list)) else 0 for i in range(4, 8)]
            else:
                expected_positions = tag_list[:8] if len(tag_list) >= 8 else tag_list + [0] * (8 - len(tag_list))
            if current_positions != expected_positions:
                if self.plc_data.print_mode:
                    for i in range(min(4, len(tag_list))):
                        tag_value_i = tag_list[i]
                        tag_name1 = f"Web_TagPositions[{i}]"
                        tag_name2 = f"Web_TagPositions[{i + 4}]"
                        success1 = self.plc.write(tag_name1, tag_value_i)
                        success2 = self.plc.write(tag_name2, tag_value_i)
                        if not (success1 and success2):
                            logger.error(f"Failed to write {tag_name1} or {tag_name2} with value {tag_value_i}")
                            return False, f"Failed to write {tag_name1} or {tag_name2}"
                        logger.info(f"Wrote {tag_value_i} to {tag_name1} and {tag_name2}")
                else:
                    for i in range(min(8, len(tag_list))):
                        tag_name = f"Web_TagPositions[{i}]"
                        success = self.plc.write(tag_name, tag_list[i])
                        if not success:
                            logger.error(f"Failed to write {tag_name} with value {tag_list[i]}")
                            return False, f"Failed to write {tag_name}"
                        logger.info(f"Wrote {tag_list[i]} to {tag_name}")

            if not self._set_update_flag():
                return False, "Failed to set Web_UpdateFlag"

            # Update cached data
            self.plc_data.tag_list = tag_list[:min(len(tag_list), 1999)] + [0] * max(0, 1999 - len(tag_list))
            self.plc_data.printed_status = self.plc_data.printed_status[:current_num_tags] + [0] + [0] * max(0, 1999 - new_num_tags)
            self.plc_data.num_tags = new_num_tags
            logger.info(f"Successfully appended tag {tag_value}")
            return True, "Success"
        except Exception as e:
            logger.exception(f"Error appending tag to PLC: {str(e)}")
            return False, f"PLC append error: {str(e)}"

    @with_timeout()
    def update_tag_positions(self, tag_list: list[int], num_tags: int):
        logger.info("Updating Web_TagPositions...")
        try:
            if not self.plc or not self.plc.connected:
                logger.error("No active PLC connection, attempting to reconnect")
                if not self.connect():
                    return False
            # Read Web_EightIndex
            eight_index = 0
            try:
                value = self.plc.read('Web_EightIndex')
                if value is not None and value.error is None:
                    eight_index = value.value
                    logger.debug(f"Read Web_EightIndex: {eight_index}")
                else:
                    logger.error(f"Failed to read Web_EightIndex: {value.error if value else 'No response'}")
            except Exception as e:
                logger.error(f"Error reading Web_EightIndex: {str(e)}")

            # Validate eight_index for individual mode
            if not self.plc_data.print_mode and (eight_index < 0 or eight_index > max(0, num_tags)):
                logger.warning(f"Web_EightIndex {eight_index} out of bounds for num_tags {num_tags}, setting to 0")
                eight_index = 0

            current_positions = []
            for i in range(8):
                try:
                    value = self.plc.read(f"Web_TagPositions[{i}]")
                    current_positions.append(value.value if value is not None and value.error is None else 0)
                    if value is None or value.error is not None:
                        logger.error(f"Failed to read Web_TagPositions[{i}]: {value.error if value else 'No response'}")
                except Exception as e:
                    current_positions.append(0)
                    logger.error(f"Error reading Web_TagPositions[{i}]: {str(e)}")

            if self.plc_data.print_mode:
                expected_positions = [tag_list[i] if i < min(4, len(tag_list)) else 0 for i in range(4)] + [tag_list[i - 4] if i - 4 < min(4, len(tag_list)) else 0 for i in range(4, 8)]
            else:
                expected_positions = [tag_list[eight_index + i] if eight_index + i < len(tag_list) else 0 for i in range(8)]

            if current_positions != expected_positions:
                if self.plc_data.print_mode:
                    for i in range(min(4, len(tag_list))):
                        tag_value = tag_list[i]
                        tag_name1 = f"Web_TagPositions[{i}]"
                        tag_name2 = f"Web_TagPositions[{i + 4}]"
                        success1 = self.plc.write(tag_name1, tag_value)
                        success2 = self.plc.write(tag_name2, tag_value)
                        if not (success1 and success2):
                            logger.error(f"Failed to write {tag_name1} or {tag_name2} with value {tag_value}")
                            return False
                        logger.info(f"Wrote {tag_value} to {tag_name1} and {tag_name2}")
                    for i in range(len(tag_list), 4):
                        tag_name1 = f"Web_TagPositions[{i}]"
                        tag_name2 = f"Web_TagPositions[{i + 4}]"
                        success1 = self.plc.write(tag_name1, 0)
                        success2 = self.plc.write(tag_name2, 0)
                        if not (success1 and success2):
                            logger.error(f"Failed to write {tag_name1} or {tag_name2} with value 0")
                            return False
                        logger.info(f"Wrote 0 to {tag_name1} and {tag_name2}")
                else:
                    for i in range(8):
                        tag_value = tag_list[eight_index + i] if eight_index + i < len(tag_list) else 0
                        tag_name = f"Web_TagPositions[{i}]"
                        success = self.plc.write(tag_name, tag_value)
                        if not success:
                            logger.error(f"Failed to write {tag_name} with value {tag_value}")
                            return False
                        logger.info(f"Wrote {tag_value} to {tag_name}")

                    success = self.plc.write("Web_NextEight", True)
                    if not success:
                        logger.error("Failed to set Web_NextEight to TRUE")
                        return False
                    logger.info("Wrote True to Web_NextEight")

                if not self._set_update_flag():
                    return False

                logger.info("Successfully updated Web_TagPositions")
                return True
            else:
                logger.debug("Web_TagPositions already match, no write needed")
                return True
        except Exception as e:
            logger.exception(f"Error updating Web_TagPositions: {e}")
            return False

    @with_timeout()
    def read_tag_list(self, index: int):
        try:
            if not self.plc or not self.plc.connected:
                logger.error("No active PLC connection, attempting to reconnect")
                if not self.connect():
                    return None
            tag_name = f"Web_TagList[{index}]"
            value = self.plc.read(tag_name)
            if value is not None and value.error is None:
                return {"value": value.value}
            return None
        except Exception as e:
            logger.exception(f"Error reading tag list: {str(e)}")
            return None

    @with_timeout()
    def set_tag_position(self, value: int):
        logger.info("Setting Web_TagPosition...")
        try:
            if not self.plc or not self.plc.connected:
                logger.error("No active PLC connection, attempting to reconnect")
                if not self.connect():
                    return False, "Failed to reconnect to PLC"
            tag_name = "Web_TagPosition"
            success = self.plc.write(tag_name, value)
            if not success:
                logger.error(f"Failed to write {tag_name} with value {value}")
                return False, f"Failed to write {tag_name}"
            logger.info(f"Wrote {value} to {tag_name}")

            if not self._set_update_flag():
                return False, "Failed to set Web_UpdateFlag"

            logger.info("Successfully set Web_TagPosition")
            return True, "Success"
        except Exception as e:
            logger.exception(f"Error writing to PLC in set_tag_position: {str(e)}")
            return False, f"PLC write error: {str(e)}"

    @with_timeout()
    def set_tag_index(self, value: int):
        logger.info("Setting Web_TagIndex...")
        try:
            if not self.plc or not self.plc.connected:
                logger.error("No active PLC connection, attempting to reconnect")
                if not self.connect():
                    return False, "Failed to reconnect to PLC"
            tag_name = "Web_TagIndex"
            success = self.plc.write(tag_name, value)
            if not success:
                logger.error(f"Failed to write {tag_name} with value {value}")
                return False, f"Failed to write {tag_name}"
            logger.info(f"Wrote {value} to {tag_name}")

            if not self._set_update_flag():
                return False, "Failed to set Web_UpdateFlag"

            logger.info("Successfully set Web_TagIndex")
            return True, "Success"
        except Exception as e:
            logger.exception(f"Error writing to PLC in set_tag_index: {str(e)}")
            return False, f"PLC write error: {str(e)}"

    @with_timeout()
    def set_num_tags(self, value: int):
        logger.info("Setting Web_NumTags...")
        try:
            if not self.plc or not self.plc.connected:
                logger.error("No active PLC connection, attempting to reconnect")
                if not self.connect():
                    return False, "Failed to reconnect to PLC"
            tag_name = "Web_NumTags"
            current_value = self.plc.read(tag_name).value if self.plc.read(tag_name) and self.plc.read(tag_name).error is None else None
            if current_value != value:
                success = self.plc.write(tag_name, value)
                if not success:
                    logger.error(f"Failed to write {tag_name} with value {value}")
                    return False, f"Failed to write {tag_name}"
                logger.info(f"Wrote {value} to {tag_name}")

            if not self._set_update_flag():
                return False, "Failed to set Web_UpdateFlag"

            logger.info("Successfully set Web_NumTags")
            return True, "Success"
        except Exception as e:
            logger.exception(f"Error writing to PLC in set_num_tags: {str(e)}")
            return False, f"PLC write error: {str(e)}"

    @with_timeout()
    def set_init_complete(self, value: bool = False):
        logger.info("Setting Web_InitComplete...")
        try:
            if not self.plc or not self.plc.connected:
                logger.error("No active PLC connection, attempting to reconnect")
                if not self.connect():
                    return False, "Failed to reconnect to PLC"
            tag_name = "Web_InitComplete"
            current_value = self.plc.read(tag_name).value if self.plc.read(tag_name) and self.plc.read(tag_name).error is None else None
            if current_value != value:
                success = self.plc.write(tag_name, value)
                if not success:
                    logger.error(f"Failed to write {tag_name} with value {value}")
                    return False, f"Failed to write {tag_name}"
                logger.info(f"Wrote {value} to {tag_name}")

            if not self._set_update_flag():
                return False, "Failed to set Web_UpdateFlag"

            logger.info("Successfully set Web_InitComplete")
            return True, "Success"
        except Exception as e:
            logger.exception(f"Error writing to PLC in set_init_complete: {str(e)}")
            return False, f"PLC write error: {str(e)}"

    @with_timeout()
    def reset_all(self):
        logger.info("Performing full system reset...")
        try:
            if not self.plc or not self.plc.connected:
                logger.error("No active PLC connection, attempting to reconnect")
                if not self.connect():
                    return False, "Failed to reconnect to PLC"
            tag_name = "Web_InitComplete"
            success = self.plc.write(tag_name, False)
            if not success:
                logger.error(f"Failed to write {tag_name} with value False")
                return False, f"Failed to write {tag_name}"
            logger.info(f"Wrote False to {tag_name}")

            value = self.plc.read("Web_NumTags")
            current_num_tags = value.value if value is not None and value.error is None else 0

            self.plc_data.print_mode = False
            logger.info("Set print_mode to individual")

            all_successful = True
            current_positions = [self.plc.read(f"Web_TagPositions[{i}]").value if self.plc.read(f"Web_TagPositions[{i}]") and self.plc.read(f"Web_TagPositions[{i}]").error is None else 1 for i in range(8)]
            if any(pos != 0 for pos in current_positions):
                for i in range(8):
                    tag_name = f"Web_TagPositions[{i}]"
                    success = self.plc.write(tag_name, 0)
                    if not success:
                        logger.error(f"Failed to reset {tag_name} to 0")
                        all_successful = False
                    logger.info(f"Reset {tag_name} to 0")

            current_tag_list = [self.plc.read(f"Web_TagList[{i}]").value if self.plc.read(f"Web_TagList[{i}]") and self.plc.read(f"Web_TagList[{i}]").error is None else 1 for i in range(min(current_num_tags, 1999))]
            if any(tag != 0 for tag in current_tag_list):
                for i in range(min(current_num_tags, 1999)):
                    tag_name = f"Web_TagList[{i}]"
                    success = self.plc.write(tag_name, 0)
                    if not success:
                        logger.error(f"Failed to reset {tag_name} to 0")
                        all_successful = False
                    logger.info(f"Reset {tag_name} to 0")

            current_printed_status = [self.plc.read(f"Web_PrintedStatus[{i}]").value if self.plc.read(f"Web_PrintedStatus[{i}]") and self.plc.read(f"Web_PrintedStatus[{i}]").error is None else 1 for i in range(min(current_num_tags, 1999))]
            if any(status != 0 for status in current_printed_status):
                for i in range(min(current_num_tags, 1999)):
                    tag_name = f"Web_PrintedStatus[{i}]"
                    success = self.plc.write(tag_name, 0)
                    if not success:
                        logger.error(f"Failed to reset {tag_name} to 0")
                        all_successful = False
                    logger.info(f"Reset {tag_name} to 0")

            current_num_tags_value = self.plc.read("Web_NumTags").value if self.plc.read("Web_NumTags") and self.plc.read("Web_NumTags").error is None else 1
            if current_num_tags_value != 0:
                tag_name = "Web_NumTags"
                success = self.plc.write(tag_name, 0)
                if not success:
                    logger.error(f"Failed to reset {tag_name} to 0")
                    all_successful = False
                logger.info(f"Reset {tag_name} to 0")

            if not self._set_update_flag():
                return False, "Failed to set Web_UpdateFlag"

            if all_successful:
                self.plc_data.tag_list = [0] * 2000
                self.plc_data.printed_status = [0] * 2000
                self.plc_data.num_tags = 0
                logger.info("Updated local plc_data with zeroed values")
            else:
                logger.warning("Reset incomplete due to write failures")

            return all_successful, "Success" if all_successful else "Partial reset due to write failures"
        except Exception as e:
            logger.exception(f"Error during reset: {str(e)}")
            return False, f"Reset error: {str(e)}"

    @with_timeout()
    def set_print_mode(self, value: bool):
        logger.info("Setting print_mode...")
        try:
            if self.plc_data.print_mode != value:
                self.plc_data.print_mode = value
                logger.info(f"Set print_mode to {'duplicated' if value else 'individual'}")
                if self.plc_data.num_tags > 0:
                    if not self.plc or not self.plc.connected:
                        logger.error("No active PLC connection, attempting to reconnect")
                        if not self.connect():
                            return False, "Failed to reconnect to PLC"
                    success, _ = self.update_tag_positions(self.plc_data.tag_list, self.plc_data.num_tags)
                    if not success:
                        return False, "Failed to update tag positions"
                    if not self._set_update_flag():
                        return False, "Failed to set Web_UpdateFlag"
            return True, "Success"
        except Exception as e:
            logger.exception(f"Error setting print_mode: {str(e)}")
            return False, f"Error setting print_mode: {str(e)}"
