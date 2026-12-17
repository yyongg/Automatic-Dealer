"""Receive player puck button presses from an RYLR998 LoRa module on the Pi's UART.

Wiring (RYLR998 runs on 3.3 V, the same logic level as the Pi):
    RYLR998 VDD -> Pi 3.3 V (pin 1)      RYLR998 GND -> Pi GND (pin 6)
    RYLR998 TXD -> Pi GPIO15 / RXD (pin 10)
    RYLR998 RXD -> Pi GPIO14 / TXD (pin 8)
On a Raspberry Pi 5 these header pins are UART0, /dev/ttyAMA0 (/dev/serial0 is
the separate debug connector). Enable it, then reboot:
    add `dtparam=uart0=on` to /boot/firmware/config.txt
    remove `console=serial0,115200` from /boot/firmware/cmdline.txt
Install pyserial with `sudo apt install python3-serial`.

Every puck and the Pi must use an RYLR998; the older RYLR896 rejects these
radio settings (NETWORKID=18, preamble 12).

Radio protocol
--------------
Puck N's radio has address N+1 (1-8); the Pi's radio is address 0. Each puck
sends one LoRa message per button press, broadcast (destination 0) to every module:

    puck<N>:<ACTION>        e.g. "puck3:RAISE"

N is the puck's ID, 0-7, and puck N belongs to seat N (puck0 is Player 1).
ACTION is one of:

    Button 1  CALL   check or call; confirms a bet amount
    Button 2  RAISE  bet or raise; each extra press adds one bet step
    Button 3  FOLD   fold (press again to confirm); lowers a bet amount
    Button 4  DEAL   ask the dealer for a card

The module passes each message to the Pi as
    +RCV=<sender address>,<length>,<data>,<RSSI>,<SNR>

Run this file on its own to check the radio link:
    python3 rf_receiver.py
"""

import re
from dataclasses import dataclass

PUCK_ACTIONS = ("CALL", "RAISE", "FOLD", "DEAL")
MAX_PUCKS = 8
DEFAULT_PORT = "/dev/ttyAMA0"  # Pi 5 header UART (GPIO14/15)
DEFAULT_BAUD = 115200  # RYLR998 factory default

# Radio settings, sent to the module at every start-up. They must match the pucks:
# rf_config in firmware/puck-transmitter/Core/Src/transmitter.c
RADIO_CONFIG = (
    "AT",  # just checks the module answers (+OK)
    "AT+ADDRESS=0",  # the pucks use 1-8
    "AT+NETWORKID=18",
    "AT+BAND=915000000",
    "AT+PARAMETER=9,7,1,12",
)

_MESSAGE = re.compile(r"puck([0-7])[:\s]?([A-Za-z]+)")


@dataclass(frozen=True)
class Packet:
    """One +RCV line from the RYLR998."""
    address: int
    data: str
    rssi: int
    snr: int


@dataclass(frozen=True)
class PuckPress:
    """One decoded button press."""
    puck: int
    action: str
    rssi: int = 0


def parse_rcv(line):
    """Parse '+RCV=<addr>,<len>,<data>,<rssi>,<snr>'. Returns a Packet or None.

    The data field is cut out by its stated length, so it may contain commas.
    """
    line = line.strip()
    if not line.startswith("+RCV="):
        return None
    try:
        address, length, rest = line[len("+RCV="):].split(",", 2)
        address, length = int(address), int(length)
        data, tail = rest[:length], rest[length:]
        if len(data) != length or not tail.startswith(","):
            return None
        rssi, snr = (int(value) for value in tail[1:].split(","))
    except ValueError:
        return None
    return Packet(address, data, rssi, snr)


def parse_message(data, rssi=0):
    """Parse a puck message such as 'puck3:RAISE'. Returns a PuckPress or None."""
    match = _MESSAGE.fullmatch(data.strip())
    if match is None:
        return None
    action = match.group(2).upper()
    if action not in PUCK_ACTIONS:
        return None
    return PuckPress(int(match.group(1)), action, rssi)


class RfReceiver:
    """Read the RYLR998 on a background thread and put each PuckPress on a queue.

    `events` only needs a put() method (queue.SimpleQueue works), so the Tkinter
    thread can drain it safely with get_nowait().
    """

    def __init__(self, events, port=DEFAULT_PORT, baud=DEFAULT_BAUD,
                 log=lambda message: None):
        import serial
        from threading import Event, Thread

        self.events = events
        self.log = log
        self.serial = serial.Serial(port, baud, timeout=0.1)
        self._error = serial.SerialException
        self._stop = Event()
        self.thread = Thread(target=self._run, name="rf-receiver", daemon=True)
        self.thread.start()
        log(f"Listening on {port} at {baud} baud")

    def _configure(self):
        """Send RADIO_CONFIG. The +OK replies are logged by _run."""
        for command in RADIO_CONFIG:
            self.serial.write(command.encode("ascii") + b"\r\n")
            if self._stop.wait(0.2):  # the module takes one command at a time
                return

    def _run(self):
        try:
            self._configure()
        except (self._error, OSError) as error:
            self.log(f"Serial error, receiver stopped: {error}")
            return
        buffer = b""
        while not self._stop.is_set():
            try:
                buffer += self.serial.read(self.serial.in_waiting or 1)
            except (self._error, OSError) as error:
                if not self._stop.is_set():
                    self.log(f"Serial error, receiver stopped: {error}")
                return
            # Only handle whole lines; a read can end partway through one.
            *lines, buffer = buffer.split(b"\n")
            for raw in lines:
                self._handle(raw.decode("ascii", "replace").strip())

    def _handle(self, line):
        if not line:
            return
        packet = parse_rcv(line)
        if packet is None:
            self.log(f"module: {line}")  # +OK, +READY, +ERR=..., etc.
            return
        press = parse_message(packet.data, packet.rssi)
        if press is None:
            self.log(f"ignored message from {packet.address}: {packet.data!r}")
            return
        self.log(f"puck{press.puck} {press.action} (RSSI {packet.rssi}, SNR {packet.snr})")
        self.events.put(press)

    def close(self):
        self._stop.set()
        self.thread.join(timeout=1)
        self.serial.close()


def main():
    import argparse
    from queue import SimpleQueue

    parser = argparse.ArgumentParser(description="Print puck presses received by the RYLR998")
    parser.add_argument("--port", default=DEFAULT_PORT)
    parser.add_argument("--baud", type=int, default=DEFAULT_BAUD)
    args = parser.parse_args()

    receiver = RfReceiver(SimpleQueue(), args.port, args.baud,
                          log=lambda message: print(message, flush=True))
    print("Press puck buttons; Ctrl+C to stop.")
    try:
        receiver.thread.join()
    except KeyboardInterrupt:
        pass
    finally:
        receiver.close()


if __name__ == "__main__":
    main()
