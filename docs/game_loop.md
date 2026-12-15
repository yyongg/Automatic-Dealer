# Game loop plan

How The House runs a full hand of Texas Hold'em: what each subsystem does, and how the Raspberry Pi
uses them together. It combines the [software diagram](media/sprint%203/software_diagram.png), the
[system diagram](media/sprint%203/system_diagram.png), the [pin diagram](media/rasp_pi_gpio_pins.jpeg)
and the code in `firmware/`.

Anything marked **Decide** or **Measure** is not settled by those sources.

**Names used here**

- **Lift 1**: the main scissor lift. Its tray carries the deck.
- **Slots**: the tower of 7 card slots, raised and lowered by its own scissor lift ("scissor lift 2").
- **Dealer**: the box the shuffled deck ends up in, with the wheel that launches cards.
- **Base**: the stepper-driven wheel that turns the whole machine.
- **Board**: the five shared cards in the middle of the table.

## 1. One hand from start to finish

```mermaid
stateDiagram-v2
    [*] --> HOME
    HOME --> SETUP: all switches found
    SETUP --> LOAD: players and seats set
    LOAD --> SHUFFLE: button 1, deck is in
    SHUFFLE --> TRANSFER: last pass done
    TRANSFER --> DEAL_HOLE: deck in dealer, gate closed
    DEAL_HOLE --> BET: 2 cards each
    BET --> DEAL_BOARD: betting round over
    DEAL_BOARD --> BET: cards out
    DEAL_BOARD --> SHOWDOWN: 5 cards out, no betting left
    BET --> SHOWDOWN: river betting over
    BET --> COLLECT: everyone else folded
    SHOWDOWN --> COLLECT: pot awarded
    COLLECT --> LOAD: rest of deck ejected
```

Any state can go to `FAULT` (section 5).

| State | Machine | Screen | Pucks | Ends when |
|---|---|---|---|---|
| HOME | Finds every limit switch, lift 1 goes to the top | "Homing" | Ignored | All axes homed |
| SETUP | Base turns to each seat to learn its position | Player count, names, "Puck N, press when I face you" | Set count, then confirm position | Every seat and the board are stored |
| LOAD | Still, lift 1 at the top | "Insert all 52 cards, then press 1" | 1 = loaded | Button 1 |
| SHUFFLE | Lift 1, feeder, roller, slots, slot pusher | Pass and card count | Ignored | All passes restacked |
| TRANSFER | Lift 1, gate, lift pusher | "Loading dealer" | Ignored | Gate closed, lift 1 going up |
| DEAL_HOLE | Base, dealer | Who is getting a card | Ignored | 2 cards per active player |
| BET | Still, launch wheel off | Pot, stacks, whose turn | Bet, call, fold | Betting round over |
| DEAL_BOARD | Base faces the board, dealer fires 3, 1 or 1 | "Flop", "Turn", "River" | Ignored | Board has enough cards |
| SHOWDOWN | Still | Claim and confirm the winner | 1 = claim or agree, 3 = reject | Pot awarded |
| COLLECT | Dealer ejects the rest of the deck | "Collect all cards" | Ignored | Dealer empty |

## 2. Structure of the program

One Python program on the Pi, with three threads:

```
RfReceiver thread  --PuckPress-->  Tk thread (PokerTable + game loop + screen)
                                        |  commands          ^  events
                                        v                    |
                                   Machine thread (every motor, servo and switch)
```

- **The Tk thread makes all the decisions.** It must never sleep or the screen freezes. It already
  polls the puck queue every 20 ms (`poll_inputs` in `lcd.py`); the game loop goes there.
- **The Machine thread makes all the movements.** It runs one command at a time and is the only code
  that touches GPIO. A shuffle can block for minutes here without affecting the screen.
- **`PokerTable` stays motor-free**, so its tests still run on a laptop. A `FakeMachine` that only
  waits and reports "done" lets the whole game loop be tested without hardware.

| Command to the Machine | What it does |
|---|---|
| `home()` | Find every switch, park everything |
| `shuffle(passes)` | Full shuffle; deck ends on lift 1 |
| `transfer()` | Deck from lift 1 to the dealer, lift 1 back to the top |
| `deal(targets)` | Fire one card at each target in order, e.g. `[1, 2, 3, 0, 1, 2, 3, 0]` or `["board"] * 3` |
| `eject_rest(count)` | Fire the remaining cards |
| `stop()` | Called directly, not queued. Motion loops check it at every step |

The Machine sends back `Progress(text)`, `CardDealt(target)`, `Done(command)` and `Fault(step, reason)`.

### The loop

The code is [game_loop.py](../firmware/game/loop/game_loop.py), and
[firmware/game/README.md](../firmware/game/README.md) explains how the program is organised. Every 20 ms it:

1. Reads what the machine reported: progress, a dealt card, done, or a fault.
2. Reads the puck presses. They are ignored while the machine is moving.
3. When a command is done, or a press changes the game, starts the next movement.

After each betting round it compares the cards on the board with how many the street needs (0, 3, 4 or 5)
and deals the difference. The machine only counts as free once its "done" message has been read, which is
always after its last "card dealt" message. Otherwise the loop could deal the same cards twice.

That comparison is the link between betting and dealing. `PokerTable` moves to the next
street by itself, and the loop notices the board is short and deals. It also covers **all-in hands**:
`PokerTable.advance()` jumps straight to the showdown when fewer than two players have chips, without
stepping through the remaining streets, so the loop has to deal the rest of the board.

## 3. How each subsystem operates

### 3.1 Lift 1

**Job:** carry the deck between three heights: top (loading), slots level, bottom (dealer level).
**Hardware:** NEMA 17 on an M6 rod. DIR 23, STEP 25 or 24 (see section 6).

1. Home by moving down to the bottom switch. That is step 0.
2. Go to slots level by lowering from the top until the slots-level switch closes.
3. Go to the top by counting steps up from the bottom. There is no top switch in the diagrams.

A scissor lift does not rise evenly: one motor turn moves it a different height near the bottom than
near the top. Store measured step counts for each position instead of calculating them from millimetres.

### 3.2 Shuffler: feeder, roller and slots

**Job:** throw each card from lift 1 into a random slot.
**Hardware:** feeder (positional servo, 27), slot roller (continuous servo, pin in section 6), slots
stepper (DIR 20, STEP 21, direction inverted).

For each pass, with lift 1 at slots level and the slots homed:

1. Choose a random slot for each of the 52 cards. If a slot is full, choose again. **Measure** how many
   cards fit in one.
2. Start the slot roller and let it reach speed.
3. For each card: move the slots to the chosen slot, sweep the feeder once to push one card into the
   roller, then wait for the card to land before moving the slots.
4. Sweep a few extra times in case a feed missed, then stop the roller.
5. Park the feeder in the middle so the tray is clear.
6. Restack (3.3). The deck is back on lift 1, ready for another pass.

**How many passes?** One pass through 7 random slots is equivalent to a 7-way riffle shuffle. Distance
from perfectly random for 52 cards (0 is perfect, 1 is not random at all):

| Passes | 1 | 2 | 3 | 4 |
|---|---|---|---|---|
| Distance | 1.00 | 0.74 | 0.13 | 0.02 |

**Use 3 passes for a real game.** One pass looks mixed but leaves strong patterns.

**Speed is the problem.** `sequence_control.py` sweeps the feeder 1 s each way, so feeding alone takes
52 × 2 s = 104 s per pass, or over 5 minutes for three passes before counting slot movement. At 0.3 s
each way it is about 31 s per pass. Tune the feeder first, then choose the number of passes. The slots
also move 2.3 positions per card on average, so their speed matters too.

### 3.3 Restack and transfer: slot pusher, lift pusher and gate

**Job:** move the whole stack sideways, from slots to lift 1 and from lift 1 to the dealer.
**Hardware:** slot pusher (continuous servo, 17), lift pusher (continuous servo, 22), gate (positional
servo, 19). A continuous servo has no position feedback, so pushing out is timed and pulling back runs
until a limit switch closes.

*Restack, after every pass:*
1. Check that lift 1 is at slots level and the feeder is parked in the middle.
2. Push the slot pusher out, then retract it to its switch.

*Transfer, after the last pass:*
1. Lower lift 1 to the bottom switch.
2. Open the gate.
3. Push the lift pusher out, then retract it to its switch.
4. Close the gate.
5. Raise lift 1 to the top.

### 3.4 Dealer

**Job:** launch exactly one card.
**Hardware:** launch wheel (DC motor: PWM 13, IN1 5, IN2 6), dealer feeder (positional servo, 18).

1. Start the wheel at the target's duty cycle and wait for it to reach speed. The code uses 60%.
2. Once the base has stopped, sweep the feeder once: push one card into the wheel, then return.
3. Keep the wheel on between cards in the same `deal` command. Turn it off at the end so it is quiet
   and still during betting.

The software diagram shows PID speed control, but there is no speed sensor in the BOM or pin map. Run a
fixed duty cycle with a spin-up delay. **Measure** one duty cycle for players and one for the board,
which is probably closer.

### 3.5 Base

**Job:** point the dealer at a seat or at the board.
**Hardware:** NEMA 17 driving a wheel on the table, with a lazy susan bearing. DIR 7, STEP 8.

The pucks now use radio, and one receiver **cannot tell what direction a puck is in**. The machine
learns the seats during SETUP instead:

1. The screen says "Puck 1, press any button when I'm facing you".
2. The base turns slowly until that press arrives, and the step count is stored for that seat.
3. Repeat for each puck, then once more for the board, which needs a gap between two players.

This handles uneven seating and reuses parts that already work. During play, the base takes the stored
step count for the target and moves the difference, speeding up and slowing down gradually.

The base has no home switch and its wheel can slip, so error builds up. Put a tape mark on the table at
seat 1, return there during COLLECT, and offer "re-aim seats" on the screen. Keep it within half a turn
each way if any cable leaves the machine.

### 3.6 Pucks and radio

**Job:** tell the Pi which player pressed what.
**Hardware:** one STM32 and RYLR998 per puck; a matching RYLR998 on the Pi UART (14, 15).

Each press sends `puck<N>:<ACTION>` once. `rf_receiver.py` decodes it and puts it on a queue. Puck N is
always seat N. Nothing is acknowledged, so the screen changing is how a player knows a press arrived.
If it doesn't change, they press again.

| Button | LOAD | BET | SHOWDOWN |
|---|---|---|---|
| 1 CALL | Deck is in, start | Check, call or confirm | Claim or agree |
| 2 RAISE | | Bet, raise or +10 | |
| 3 FOLD | | Fold, −10 or cancel | Reject |
| 4 DEAL | | Missing card (below) | |

**Button 4 becomes "a card is missing".** The machine deals Hold'em cards by itself, so a request for an
extra card only makes sense when a feed failed. It works from the end of a deal until the first betting
press of that round: before the flop it sends a card to whoever pressed, and after that it sends one to
the board. This also covers for having no sensor that confirms a card left the dealer. The README
currently says button 4 works at any time, so it would need updating.

### 3.7 Game app and screen

**Job:** hold the rules, chips and turn order, and show everyone what is happening.
**Code:** `PokerTable` in [lcd.py](../firmware/lcd_screen/lcd.py). Betting, folding, street changes and
the winner claim already work. It needs these changes:

- `deal_card()` only prints. Replace it with commands to the Machine.
- Button 1 (or OK on the screen) after a hand starts the next one immediately. It must go through
  COLLECT, LOAD and SHUFFLE first.
- Betting presses must be ignored while the machine is moving.
- Add screens for homing, seat setup, loading, shuffling and faults, plus a STOP button that is always
  visible.
- There are no blinds, so everyone can check for free. Optional, but real Hold'em needs them.

### 3.8 Camera (stretch goal)

**Job:** read each card during the last shuffle pass, so the machine knows the deck order.
**Hardware:** Pi camera, with an IR beam planned on GPIO 4 as the trigger.

When the beam breaks, take a photo and call `recognize_card()`. Keep it optional: if a read fails, the
game carries on without it. Even without the camera, the **IR beam is worth adding**. It counts cards,
which catches missed and double feeds and confirms that all 52 were loaded.

Once the order is known, `sort_plan()` can replace the random slots to arrange the deck. It assumes cards
feed from the **top** of the deck. The shuffler CAD shows the roller under a hole in the tray, which
would feed from the **bottom**. Check this before using the sort. Random shuffling works either way.

## 4. How the full system uses each subsystem

● = moving, ○ = holding still in a required position, blank = not involved

| State | Lift 1 | Shuffler | Slot pusher | Lift pusher | Gate | Dealer | Base | Pucks | Game app |
|---|---|---|---|---|---|---|---|---|---|
| HOME | ● | ● | ● | ● | ● | | | | ● |
| SETUP | | | | | | | ● | ● | ● |
| LOAD | ○ top | | | | ○ closed | | | ● | ● |
| SHUFFLE | ● to slots level | ● | ● each pass | ○ home | ○ closed | | | | ● |
| TRANSFER | ● bottom, then top | | ○ home | ● | ● | | | | ● |
| DEAL_HOLE | | | | ○ home | ○ closed | ● | ● | | ● |
| BET | | | | | | | | ● | ● |
| DEAL_BOARD | | | | ○ home | ○ closed | ● | ● | | ● |
| SHOWDOWN | | | | | | | | ● | ● |
| COLLECT | | | | ○ home | ○ closed | ● | ● | | ● |

**Example: 4 players, dealer button on seat 3.** Hole cards go to seats 0, 1, 2, 3, 0, 1, 2, 3. After
preflop betting the base turns to the board and fires 3 cards, then 1 for the turn and 1 for the river.
That uses 13 cards, so COLLECT ejects 39. If everyone but one player folds before the flop, the board is
never dealt and COLLECT ejects 44.

Cards leave the machine face down, so **a person turns over the board cards**. The screen should say so.

**Saving time later:** once the gate closes, lift 1 is free. With a second deck, the next shuffle could
run during betting, so nobody waits between hands. The software diagram already has this path.

## 5. Safety rules and faults

The Machine checks these before every movement, because breaking one can jam or snap a part:

| Before this moves | This must be true |
|---|---|
| Lift 1 | Both pushers are at their home switches |
| Slots | Slot pusher is home, and the last card has landed |
| Slot pusher out | Lift 1 is at slots level, feeder is in the middle |
| Lift pusher out | Lift 1 is at the bottom, gate is open |
| Gate closing | Lift pusher is home |
| Base | Dealer feeder is back, no shuffle or transfer running |

**Homing order:** retract both pushers, close the gate, park both feeders, home the slots, then lift 1 to
the bottom and up to the top.

**Faults:** every move towards a switch has a time limit. If the switch doesn't close in time, or someone
presses STOP:

1. Stop all motors and show which step failed, such as "Lift pusher did not return".
2. A person clears the jam and presses Continue.
3. Home everything again, then retry the step or restart the hand. Homing lowers lift 1, so any cards on
   it must come out first.

Chips and bets live in `PokerTable`, so a jam does not lose them.

## 6. Pin map and wiring

**The pin diagram and the code disagree.** The diagram was committed later (Dec 11, code Dec 8), so it is
probably right, but check the actual wires first:

| Signal | Pin diagram | `sequence_control.py` and `motor_gui.py` |
|---|---|---|
| Lift 1 STEP | 25 | 24 |
| Slot roller | Servo 5 on 9, or servo 7 on 11 | 10 |
| Seventh servo | The other one of 9 and 11 | Not in the code |

Everything else matches:

| Device | Pins (BCM) |
|---|---|
| Slots stepper | DIR 20, STEP 21 |
| Base stepper | DIR 7, STEP 8 |
| Lift 1 stepper DIR | 23 |
| Launch wheel | PWM 13, IN1 5, IN2 6 |
| Gate / shuffler feeder / dealer feeder | 19 / 27 / 18 |
| Slot pusher / lift pusher | 17 / 22 |
| Radio | TX 14, RX 15 |
| IR beam (planned) | 4 |

**Limit switches have no pins assigned anywhere.** These five are free in both the diagram and the code:

| Switch | Proposed pin |
|---|---|
| Lift 1 at slots level | 2 |
| Lift 1 at the bottom | 3 |
| Slots home | 12 |
| Slot pusher home | 16 |
| Lift pusher home | 26 |

- **Wire each switch between its pin and GND**, and read it with `Button(pin, pull_up=True)`. The system
  diagram shows about 5 V going to the switches. 5 V on a GPIO pin can destroy the Pi.
- Turn SPI and I2C off in `raspi-config`, because their pins are used here for other things.
- Power the servos from the UBEC directly, not through the Pi's 5 V pins, and join the grounds. A
  stalled servo can otherwise pull the Pi's supply down and reboot it.
- `sequence_control.py` allows pulses up to 5 ms on both feeder servos, while the GUI uses 2.5 ms. Normal
  servos stop at about 2.5 ms. Check this before copying that setting.
- Don't run `lcd.py --two-buttons`, `merge.py` or `motor.py` on the assembled machine. They reuse motor pins for other things.

## 7. Build order

The demo window ends Dec 16, so each step leaves something that can be shown. The two tracks can run at
the same time.

**Hardware track** (new `firmware/machine/`: `config.py` for pins and measured values, `machine.py`)
1. Settle the pin conflicts, wire the five switches, and print each one's state when pressed by hand.
2. Homing, safety rules and STOP.
3. `transfer()`, then `deal()` without turning, then the base.
4. `shuffle(1)`. Tune the feeder speed, then go to 3 passes.

**Software track** (laptop, with `FakeMachine`)
1. Add the states and game loop to `lcd.py`.
2. Test a normal hand, everyone folding, all-in before the flop, a missing card, and a fault mid-deal.
3. Seat setup and fault screens.

**Together:** swap `FakeMachine` for the real one, then run full hands.

**If time runs out, cut in this order:** camera, 3 passes (use 1 and shuffle by hand first), automatic
shuffle (put a hand-shuffled deck straight into the dealer). Dealing, turning, pucks and betting still
make a complete game without them.

## 8. Still to decide or measure

1. Does one push of the slot pusher clear all 7 slots, or one slot at a time? This plan assumes all. If
   it is one at a time, the restack moves the slots and pushes 7 times.
2. Is it really 7 slots? The website and `card_sort.py` say so.
3. What is the seventh servo, and which pin drives the slot roller?
4. The docs call the shuffling roller a DC motor, and the system diagram shows two DC motors. The pin
   diagram and code have only one, the launch wheel. This plan follows the code.
5. How many pucks will there be? The app allows 8 players and the website says 6, but the BOM lists 5
   microcontrollers. Players without a puck can use the screen buttons.
6. Measure: steps for each lift position and slot, push times, feeder sweep time, cards per sweep, wheel
   spin-up time, and duty cycles.
