"""Send a pair of DINT values to an Allen-Bradley Micro820 over EtherNet/IP."""

import argparse
import math
import sys

from pylogix import PLC


def send_pair(
	ip_address: str,
	position: int,
	number: int,
	position_tag: str = "TagPosition",
	number_tag: str = "TagNumber",
	start_tag: str = None,
	timeout: float = 5.0,
) -> None:
	"""Write two DINT tags, optionally requesting a print via a BOOL tag.

	The writes are sequential, not atomic. The PLC must copy both values
	when accepting StartPrint and clear that flag when ready for another pair.
	Use only one sender and do not retry an uncertain print request automatically.
	"""
	for value in (position, number):
		if type(value) is not int or not -(2**31) <= value < 2**31:
			raise ValueError("Both values must be signed 32-bit integers (DINT).")
	tags = [position_tag, number_tag]
	if start_tag is not None:
		tags.append(start_tag)
	if any(not tag or not tag.strip() for tag in tags):
		raise ValueError("PLC tag names must not be empty.")
	if len({tag.casefold() for tag in tags}) != len(tags):
		raise ValueError("Position, number, and start tags must be different.")
	if not math.isfinite(timeout) or timeout <= 0:
		raise ValueError("Timeout must be a positive, finite number of seconds.")

	with PLC(ip_address=ip_address, timeout=timeout, Micro800=True) as controller:
		if start_tag is not None:
			response = controller.Read(start_tag, datatype=0xC1)
			if response.Status != "Success":
				raise RuntimeError(f"Cannot read {start_tag}: {response.Status}")
			if response.Value != False:
				raise RuntimeError(f"{start_tag} is not FALSE; PLC is not ready.")

		for tag, value in ((position_tag, position), (number_tag, number)):
			response = controller.Write(tag, value, datatype=0xC4)
			if response.Status != "Success":
				raise RuntimeError(
					f"Write to {tag} failed: {response.Status}. "
					"The pair may be partially written; no start request was sent."
				)

		if start_tag is not None:
			response = controller.Write(start_tag, True, datatype=0xC1)
			if response.Status != "Success":
				raise RuntimeError(
					f"Start request failed: {response.Status}. "
					"Execution is uncertain; check the PLC before retrying."
				)


def main() -> int:
	parser = argparse.ArgumentParser(description=__doc__)
	parser.add_argument("--ip", default="192.168.1.100", help="PLC Ethernet IP address (default: 192.168.1.100)")
	parser.add_argument("--position-tag", default="TagPosition")
	parser.add_argument("--number-tag", default="TagNumber")
	parser.add_argument("--start-tag", help="Optional BOOL request tag, e.g. StartPrint")
	parser.add_argument("--timeout", type=float, default=5.0, help="Socket timeout in seconds")
	parser.add_argument("position", type=int, help="Tag position (DINT)")
	parser.add_argument("number", type=int, help="Tag number (DINT)")
	args = parser.parse_args()
	try:
		send_pair(
			args.ip, args.position, args.number,
			position_tag=args.position_tag,
			number_tag=args.number_tag,
			start_tag=args.start_tag,
			timeout=args.timeout,
		)
	except (OSError, RuntimeError, ValueError) as error:
		print(f"PLC operation failed: {error}", file=sys.stderr)
		return 1
	print(f"PLC accepted writes: position={args.position}, number={args.number}.")
	if args.start_tag:
		print("Start request accepted; this does not confirm printing completed.")
	return 0


if __name__ == "__main__":
	sys.exit(main())
