# Raspberry Pi to Micro820

Send a pair of integers using EtherNet/IP (TCP port 44818).
This program targets the Allen-Bradley Micro820/Micro800 family, not MicroLogix.

## PLC Setup

In Connected Components Workbench, create or identify these global variables:

| Variable | Type | Purpose |
| --- | --- | --- |
| TagPosition | DINT | First signed 32-bit integer |
| TagNumber | DINT | Second signed 32-bit integer |

Enable external read/write access for these variables as required by your
controller configuration. Download the program to the PLC. Give the Pi and PLC
different IP addresses on the same subnet, and allow TCP port 44818 between them.
In [main.py](./main.py), set `PLC_IP` to the PLC's actual address and change
`POSITION_TAG` and `NUMBER_TAG` if your variables have different names.

## Install and Run

On Raspberry Pi OS with Python 3.9 or newer and the venv package installed:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python main.py
```

This writes `25` to `TagPosition` and `12345` to `TagNumber`, then prints each
write's status returned by the library. Change the values in the `send_pair()`
call at the bottom of [main.py](./main.py) to send a different pair. For DINT
variables, values must be integers between -2147483648 and 2147483647.
The library automatically discovers the PLC tag types.

## Reuse from Python

```python
from main import send_pair

statuses = send_pair("192.168.1.10", 25, 12345)
print(statuses)
```

Each call opens a connection, writes both values, and closes the connection.
Importing the function does not connect or send anything. There is deliberately
no input validation, status checking, exception handling, or retry logic.
The function returns the two write status strings without interpreting them.

## Limits

The two writes are sequential, not atomic. A failed operation can leave one
value updated. Without a start tag, the PLC must not assume both values change
in the same scan.

This script only writes the two values. It does not set a start-print flag or
wait for the PLC to process them. If both values must be consumed together,
implement a PLC-side handshake before using this for production.

Test with printing/motion disabled first. PLC interlocks must independently
validate values and control whether equipment may operate. EtherNet/IP tag writes
are not authenticated or encrypted by this program; use a trusted isolated network.

Library reference: https://github.com/dmroeder/pylogix