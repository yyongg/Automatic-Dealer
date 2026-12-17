# Automatic-Dealer

## Player pucks

Each player has a puck with four buttons. A press is sent over LoRa (RYLR998) to a matching
module on the Raspberry Pi, and the dealer program ([firmware/lcd_screen/lcd.py](firmware/lcd_screen/lcd.py))
applies it.

### Buttons

| Button | Message | On your turn | In the raise prompt | After pressing Fold once |
|---|---|---|---|---|
| 1 | `CALL` | Check, or call if there is a bet | Submit the raise (a raise of 0 cancels it) | Cancel |
| 2 | `RAISE` | Open the raise prompt at the minimum raise | +10 (up to what every player can match) | Cancel |
| 3 | `FOLD` | Fold (asks to confirm) | −10; below the minimum the raise drops to 0. Never folds. | Confirm the fold |
| 4 | `DEAL` | Ask for a card that didn't come out. Only before betting starts in that round. | | |

The raise prompt shows how much you are raising by, what you will pay and the largest raise
allowed, with the puck buttons to change it.

Betting presses only count from the player whose turn it is. Anyone else gets a
"Not your turn" message on the screen.

On the other screens:

- **Setup:** any puck's Button 2 or 3 changes the player count, and Button 1 starts the game.
  Player names are still typed on the keyboard.
- **Showdown:** the winner presses Button 1 to claim the pot. A different player still in the
  hand then presses Button 1 to agree or Button 3 to reject the claim.
- **Finding seats:** the machine turns slowly; each player presses a button when it faces them,
  and Player 1 presses when it faces the middle of the table.
- **Insert the deck:** any puck's Button 1 starts the shuffle. This is also how each new hand starts.
- **While the machine moves** (homing, shuffling, loading the dealer, dealing, ejecting the deck),
  presses only get "Please wait for the machine".
- **Stacks view:** any puck press closes it and then counts as normal.

The line under the game display shows what each button does at that moment, or why the
last press was ignored.

### Radio messages

Puck N's radio uses LoRa address N+1 (1 to 8), and the Pi's uses 0. Each press sends one
message, broadcast (destination 0) to every module:

```
puck<N>:<ACTION>        e.g. puck3:RAISE
```

- `N` is the puck ID, 0 to 7. Puck N belongs to seat N, so `puck0` is Player 1.
  A puck with no matching seat (for example `puck5` in a 4-player game) is ignored.
- `ACTION` is `CALL`, `RAISE`, `FOLD` or `DEAL`.

The receiving RYLR998 passes each message to the Pi as
`+RCV=<sender address>,<length>,<data>,<RSSI>,<SNR>`, which
[rf_receiver.py](firmware/lcd_screen/rf_receiver.py) decodes.

### Setting up

**Pucks** ([firmware/puck-transmitter](firmware/puck-transmitter)): set `PUCK_ID` (0 to 7) in
[transmitter.c](firmware/puck-transmitter/Core/Src/transmitter.c) before flashing each puck,
or build with `-DPUCK_ID=<n>`. Give every puck a different ID.

**Raspberry Pi receiver:**

1. Wire the RYLR998 to the Pi:

   | RYLR998 | Raspberry Pi |
   |---|---|
   | VDD | 3.3 V (pin 1) |
   | GND | GND (pin 6) |
   | TXD | GPIO15 / RXD (pin 10) |
   | RXD | GPIO14 / TXD (pin 8) |

   Every puck and the Pi must use an RYLR998. The older RYLR896 rejects the radio
   settings, and a puck can't tell, so its presses never arrive.
2. Enable the header UART. On a Raspberry Pi 5 it is `/dev/ttyAMA0` (`/dev/serial0` is the
   separate debug connector):

   ```
   echo "dtparam=uart0=on" | sudo tee -a /boot/firmware/config.txt
   sudo sed -i 's/console=serial0,115200 //' /boot/firmware/cmdline.txt
   sudo reboot
   ```
3. Install pyserial: `sudo apt install python3-serial`.
4. Check the radio link. This prints every press it receives:

   ```
   python3 firmware/lcd_screen/rf_receiver.py
   ```

5. Run the game. It listens to the pucks on `/dev/ttyAMA0` by default:

   ```
   python3 firmware/lcd_screen/lcd.py --fullscreen
   ```

   If the radio can't be opened, the game warns and runs without pucks. Use `--rf /dev/ttyUSB0`
   for another port (with `--rf`, a missing radio is an error), or `--no-rf` to play without
   pucks. Add `--debug-rf` to print every message from the module.

The touchscreen buttons, keyboard and GPIO buttons still work alongside the pucks.

### Testing without hardware

```
cd firmware/lcd_screen
python3 test_puck_controls.py
```

### The machine

`lcd.py` runs the whole machine through the game loop in [firmware/game](firmware/game/README.md):
home → find seats → for each hand: shuffle → load the dealer → deal hole cards → bet → deal flop, turn
and river between betting rounds → showdown → eject the rest of the deck. It sends each step only after
the machine has replied that the step before is done (or failed, which shows the fault on screen).

The files that drive the real motors (`firmware/game/parts/`) are blank until the hardware is calibrated.
Until they are all written, `lcd.py` uses the simulated machine and says so at the bottom of the screen.
`--simulate` forces it. `--debug-machine` prints every command and its reply:

```
python3 firmware/lcd_screen/lcd.py --no-rf --debug-machine
[MACHINE] -> shuffle(3)
[MACHINE] <- shuffle done
[MACHINE] -> transfer()
[MACHINE] <- transfer done
[MACHINE] -> deal([1, 0, 1, 0])
...
```
