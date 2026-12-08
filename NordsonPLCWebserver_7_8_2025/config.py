import os

# PLC configuration
PLC_IP = "192.168.1.100"
PROGRAM_NAME = ""  # Controller Scope tags with Web_ prefix

# CORS configuration
CORS_ORIGINS = [
    "http://localhost:8080",
    "http://127.0.0.1:8080",
    "null"  # Allow null for file:// testing
]

# Path to the HTML file
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
HTML_FILE = os.path.join(SCRIPT_DIR, "index_vanilla.html")