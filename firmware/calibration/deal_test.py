"""Push a deck into the dealer and deal cards from it, with the real gate, lift pusher and dealer.

It runs the game's own transfer() and deal(), through Movements, so the safety checks apply.
Lift 1 stays fixed at the bottom, and the base, slots, shuffler and slot pusher are not wired yet,
so stand-ins that never move take their place.

Calibrate the gate, lift_pusher, launcher_feeder and launcher_weight first, and paste their numbers
into game/parts/ (python3 -m calibration.show). Then run on the Pi, from the firmware folder:
    python3 -m calibration.deal_test --cards 5
    python3 -m calibration.deal_test --cards 3 --board --no-transfer

Tune the launch wheel numbers at the top of game/parts/launcher.py until each card flies the right
distance. Ctrl-C stops everything.
"""
import argparse

from game.deal.deal import deal
from game.deal.transfer import transfer
from game.movements import Movements
from game.parts.faults import MachineFault, StopSignal
from game.parts.hardware import Hardware, NotCalibrated
from game.parts.interfaces import Level
from game.targets import BOARD, name_of


class NotWired:
    """Stands in for a part that is not wired yet. It never moves, and every check on it passes."""
    level = Level.BOTTOM  # lift 1 is fixed at the bottom for now
    is_home = True
    is_parked = True

    def __init__(self, name: str):
        self._name = name

    def __getattr__(self, method: str):
        return lambda *args: print(f"  ({self._name} is not wired: skipped {method})")

    def stop(self):
        pass


def connect(stop: StopSignal) -> Hardware:
    from game.parts.gate import Gate
    from game.parts.launcher import Launcher
    from game.parts.lift_pusher import LiftPusher

    try:
        return Hardware(lift=NotWired("Lift 1"), slots=NotWired("Slots"), shuffler=NotWired("Shuffler"),
                        slot_pusher=NotWired("Slot pusher"), lift_pusher=LiftPusher(stop),
                        gate=Gate(stop), launcher=Launcher(stop), base=NotWired("Base"))
    except NotCalibrated as missing:
        raise SystemExit(str(missing)) from None


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--cards", type=int, default=5, help="how many cards to deal")
    parser.add_argument("--board", action="store_true", help="throw as far as the board, not a player")
    parser.add_argument("--no-transfer", action="store_true", help="the deck is already in the dealer")
    args = parser.parse_args()

    hardware = connect(StopSignal())
    moves = Movements(hardware)
    target = BOARD if args.board else 0
    try:
        print("Getting ready: lift pusher home, gate closed, dealer parked")
        moves.retract_pushers()
        moves.close_gate()
        moves.park_feeders()
        if not args.no_transfer:
            input("Put the deck on lift 1, then press Enter to push it into the dealer ")
            transfer(moves)
        print(f"Dealing {args.cards} cards at {name_of(target)}")
        deal(moves, [target] * args.cards, {target: 0},
             lambda dealt: print(f"  launched a card at {name_of(dealt)}"))
    except MachineFault as fault:
        print(f"Fault: {fault.step}: {fault.reason}")
    except KeyboardInterrupt:
        print("\nstopped")
    finally:
        hardware.stop()


if __name__ == "__main__":
    main()
