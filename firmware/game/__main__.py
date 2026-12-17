"""Starts the game. Run from the firmware folder: python3 -m game --simulate"""
import argparse
from queue import SimpleQueue

from game.loop.game_loop import GameLoop
from game.machine.machine import Machine
from game.parts.faults import StopSignal
from game.parts.hardware import NotWrittenYet, connect
from game.parts.simulated import simulate
from game.screen.screen import Screen


def main():
    parser = argparse.ArgumentParser(prog="python3 -m game", description="The House: automatic poker dealer")
    parser.add_argument("--simulate", action="store_true", help="use a pretend machine instead of the motors")
    parser.add_argument("--rf", nargs="?", const="/dev/ttyAMA0", metavar="PORT",
                        help="listen to the pucks on PORT (default /dev/ttyAMA0)")
    parser.add_argument("--debug-rf", action="store_true", help="print every message from the radio")
    parser.add_argument("--fullscreen", action="store_true")
    args = parser.parse_args()

    puck_presses = SimpleQueue()
    receiver = None
    machine = None
    try:
        if args.rf:
            receiver = connect_pucks(puck_presses, args.rf, args.debug_rf, parser)
        machine = connect_machine(args.simulate, parser)
        Screen(GameLoop(machine, puck_presses), args.fullscreen).run()
    finally:
        if machine:
            machine.close()
        if receiver:
            receiver.close()


def connect_machine(simulated: bool, parser) -> Machine:
    stop = StopSignal()
    if simulated:
        hardware, _ = simulate(stop)
    else:
        try:
            hardware = connect(stop)
        except NotWrittenYet as missing:
            parser.error(f"These parts are not written yet: {missing}. Use --simulate to run without them.")
    return Machine(hardware, stop)


def connect_pucks(presses: SimpleQueue, port: str, debug: bool, parser):
    from lcd_screen.rf_receiver import RfReceiver
    log = (lambda message: print(f"[RF] {message}", flush=True)) if debug else (lambda message: None)
    try:
        return RfReceiver(presses, port, log=log)
    except ImportError:
        parser.error("--rf needs pyserial: sudo apt install python3-serial")
    except OSError as error:
        parser.error(f"Cannot open the radio on {port}: {error}")


if __name__ == "__main__":
    main()
