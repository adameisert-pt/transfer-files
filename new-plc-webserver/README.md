# Raspberry Pi to Micro820

Send a tag position and tag number using EtherNet/IP (TCP port 44818).
This program targets the Allen-Bradley Micro820/Micro800 family, not MicroLogix.

## PLC Setup

In Connected Components Workbench, create or identify these global variables:

| Variable | Type | Purpose |
| --- | --- | --- |
| TagPosition | DINT | First signed 32-bit integer |
| TagNumber | DINT | Second signed 32-bit integer |
| StartPrint | BOOL | Optional request flag, initially FALSE |

Enable external read/write access for these variables as required by your
controller configuration. Download the program to the PLC. Give the Pi and PLC
different IP addresses on the same subnet, and allow TCP port 44818 between them.
Replace the example IP address below with the PLC's actual address.

## Install and Run

On Raspberry Pi OS with Python 3 and the venv package installed:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python main.py --ip 192.168.1.10 25 12345
```

This writes `25` to `TagPosition` and `12345` to `TagNumber` without starting a
print. Values must be integers between -2147483648 and 2147483647. If your actual
PLC variables use INT, REAL, or another type, change the validation and CIP data
type in the sender to match before using it.

Use your own variable names and optionally request printing:

```sh
.venv/bin/python main.py --ip 192.168.1.10 \
  --position-tag TagPosition --number-tag TagNumber --start-tag StartPrint \
  25 12345
```

The reusable `send_pair()` function in main.py can also be called from another
Python program. Connections close on success and on failure. CLI failures return
exit code 1; argument errors return exit code 2.

## PLC Handshake and Limits

The two writes are sequential, not atomic. A failed operation can leave one
value updated. Without a start tag, the PLC must not assume both values change
in the same scan.

With `--start-tag`, the sender first checks that the BOOL is FALSE, writes each
DINT individually, checks each response, and then sets the BOOL TRUE. Your PLC
logic must copy both values into its working variables when accepting that
request, and reset the BOOL only when ready for the next pair. The Python program
does not pulse or reset the flag, wait for completion, or retry automatically.
Use only one sender. A timeout on the final write leaves execution uncertain;
check PLC state before resending. For a reliable production queue across network
failures, add PLC-side request IDs and acknowledgements to prevent duplicates.

Test with printing/motion disabled first. PLC interlocks must independently
validate values and control whether equipment may operate. EtherNet/IP tag writes
are not authenticated or encrypted by this program; use a trusted isolated network.

Library reference: https://github.com/dmroeder/pylogix