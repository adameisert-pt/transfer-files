from pylogix import PLC


PLC_IP = "192.168.1.10"
POSITION_TAG = "TagPosition"
NUMBER_TAG = "TagNumber"


def send_pair(plc_ip: str, position: int, number: int) -> tuple[str, str]:
    """Write two PLC tags and return their individual status strings."""
    with PLC() as plc:
        plc.IPAddress = plc_ip
        plc.Micro800 = True
        position_result = plc.Write(POSITION_TAG, position)
        number_result = plc.Write(NUMBER_TAG, number)
        return position_result.Status, number_result.Status


if __name__ == "__main__":
    position_status, number_status = send_pair(PLC_IP, 25, 12345)
    print(f"{POSITION_TAG}: {position_status}")
    print(f"{NUMBER_TAG}: {number_status}")