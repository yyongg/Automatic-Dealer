"""Wait for a puck button press from the RYLR998 LoRa receiver on a Raspberry Pi.

    from puck_input import wait_for_press

    press = wait_for_press()                          # any puck, any button
    press = wait_for_press(pucks={0}, actions={"DEAL"}, timeout=10)
    if press:
        print(press.puck, press.action)

Wiring, serial setup and the radio protocol are described in
firmware/lcd_screen/rf_receiver.py, which this module uses to talk to the radio.
The radio is opened on the first call and stays open until the program exits,
so presses made between calls are kept, not lost.
"""
import atexit
import sys
from pathlib import Path
from queue import Empty, SimpleQueue
from time import monotonic

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "lcd_screen"))
from rf_receiver import DEFAULT_BAUD, DEFAULT_PORT, PUCK_ACTIONS, RfReceiver  # noqa: E402

_events = SimpleQueue()
_receiver = None


def _open(port, baud, log=lambda message: None):
    global _receiver
    if _receiver is None:
        _receiver = RfReceiver(_events, port, baud, log=log)
        atexit.register(close)
    return _receiver


def wait_for_press(timeout=None, pucks=None, actions=None, discard_old=False,
                   port=DEFAULT_PORT, baud=DEFAULT_BAUD):
    """Block until a puck button is pressed and return it as a PuckPress.

    PuckPress has .puck (0-7), .action ("CALL", "RAISE", "FOLD" or "DEAL")
    and .rssi.

    timeout: seconds to wait; None waits forever. Returns None on timeout.
    pucks: only accept presses from these puck IDs, e.g. {0, 2}. None = any.
    actions: only accept these actions, e.g. {"DEAL"}. None = any.
        Presses that don't match are thrown away.
    discard_old: drop presses made before this call, so only a new press counts.
    port, baud: used only by the first call, which opens the radio.
    """
    if actions is not None:
        actions = {action.upper() for action in actions}
        unknown = actions - set(PUCK_ACTIONS)
        if unknown:
            raise ValueError(f"unknown actions {sorted(unknown)}; use {PUCK_ACTIONS}")

    receiver = _open(port, baud)
    if discard_old:
        while not _events.empty():
            _events.get_nowait()

    deadline = None if timeout is None else monotonic() + timeout
    while True:
        if not receiver.thread.is_alive():
            raise RuntimeError("RF receiver stopped; check the serial port and wiring")
        # Wake up regularly to notice a dead receiver thread.
        wait = 0.5 if deadline is None else min(0.5, deadline - monotonic())
        if wait <= 0:
            return None
        try:
            press = _events.get(timeout=wait)
        except Empty:
            continue
        if (pucks is None or press.puck in pucks) and \
                (actions is None or press.action in actions):
            return press


def close():
    """Close the radio. Called automatically when the program exits."""
    global _receiver
    if _receiver is not None:
        _receiver.close()
        _receiver = None


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Print puck presses and radio module replies")
    parser.add_argument("--port", default=DEFAULT_PORT)
    parser.add_argument("--baud", type=int, default=DEFAULT_BAUD)
    args = parser.parse_args()

    # Also print the module's replies (+OK, +ERR=...) and messages that don't
    # parse, so a silent link can be told apart from a dead serial port.
    # Each press is printed by this log as "puck<N> <ACTION> (RSSI .., SNR ..)".
    _open(args.port, args.baud, log=lambda message: print(message, flush=True))
    print("Press puck buttons; Ctrl+C to stop.", flush=True)
    try:
        while True:
            wait_for_press()
    except KeyboardInterrupt:
        pass
