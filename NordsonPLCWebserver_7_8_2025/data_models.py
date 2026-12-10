from pydantic import BaseModel

class PLCData:
    def __init__(self):
        self.tag_list: list[int] = []
        self.printed_status: list[int] = []
        self.num_tags: int = 0
        self.print_mode: bool = False
        self.status = {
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
            "Web_EightIndex": 0  # Added Web_EightIndex
        }

    def update_mock_status(self):
        self.status["PrinterRunning"] = False
        self.status["TagPosition"] = 0
        self.status["TagIndex"] = 0
        self.status["TagDoneBuzzer"] = False
        self.status["EightDoneBuzzer"] = False
        self.status["LaserPower"] = False
        self.status["NumTags"] = self.num_tags
        self.status["FullControl"] = False
        self.status["PrintedStatus"] = self.printed_status or [0] * min(self.num_tags, 1999)
        self.status["Web_TagPositions"] = self.tag_list[:8] if not self.print_mode else (self.tag_list[:4] + self.tag_list[:4]) if self.tag_list else [0] * 8
        self.status["print_mode"] = self.print_mode
        self.status["tag_list"] = self.tag_list or [0] * min(self.num_tags, 1999)
        self.status["Bit1"] = False
        self.status["Bit2"] = False
        self.status["Bit3"] = False
        self.status["Bit4"] = False
        self.status["PositionBit0"] = False
        self.status["PositionBit1"] = False
        self.status["PositionBit2"] = False
        self.status["Web_InitComplete"] = False
        self.status["Web_EightIndex"] = 0  # Added Web_EightIndex

class StatusResponse(BaseModel):
    PrinterRunning: bool
    TagPosition: int
    TagIndex: int
    TagDoneBuzzer: bool
    EightDoneBuzzer: bool
    LaserPower: bool
    NumTags: int
    FullControl: bool
    PrintedStatus: list[int]
    Web_TagPositions: list[int]
    print_mode: bool
    tag_list: list[int]
    Bit1: bool
    Bit2: bool
    Bit3: bool
    Bit4: bool
    PositionBit0: bool
    PositionBit1: bool
    PositionBit2: bool
    Web_InitComplete: bool
    Web_EightIndex: int  # Added Web_EightIndex

