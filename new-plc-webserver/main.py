from pylogix import PLC


PLC_IP = "192.168.1.100"
POSITION_TAG = "TagPosition"
NUMBER_TAG = "TagNumber"
TAG_NUMBER_ARRAY = "TagNumberArray"
TAG_NUMBER_ARRAY_READY = "TagNumberArrayReady"


def send_pair(plc_ip: str, position: int, number: int) -> tuple[str, str]:
    """Write two PLC tags and return their individual status strings."""
    with PLC() as plc:
        plc.IPAddress = plc_ip
        plc.Micro800 = True
        position_result = plc.Write(POSITION_TAG, position)
        number_result = plc.Write(NUMBER_TAG, number)
        return position_result.Status, number_result.Status


def send_array(plc_ip, tag, values):
    with PLC() as plc:
        plc.IPAddress = plc_ip
        plc.Micro800 = True

        plc.Write(TAG_NUMBER_ARRAY_READY, False)
        array_result = plc.Write(TAG_NUMBER_ARRAY, values)
        plc.Write(TAG_NUMBER_ARRAY_READY, True)

        return array_result.Status

if __name__ == "__main__":
    position_status, number_status = send_pair(PLC_IP, 0, 0)
    print(f"{POSITION_TAG}: {position_status}")
    print(f"{NUMBER_TAG}: {number_status}")

    array_status = send_array(PLC_IP, TAG_NUMBER_ARRAY, [25, 12345, 30, 6789])
    print(f"{TAG_NUMBER_ARRAY}: {array_status}")
