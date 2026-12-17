# Automatic-Dealer

## Player pucks

Each player has a puck with four buttons. A press is sent over LoRa (RYLR998) to a matching
module on the Raspberry Pi, and the LCD game app ([firmware/lcd_screen/lcd.py](firmware/lcd_screen/lcd.py))
applies it.

### Buttons

| Button | Message | On your turn | While choosing a bet amount | After pressing Fold once |
|---|---|---|---|---|
| 1 | `CALL` | Check, or call if there is a bet | Confirm the amount | Cancel |
| 2 | `RAISE` | Bet or raise, starting at the minimum | +10 | Cancel |
| 3 | `FOLD` | Fold (asks to confirm) | −10, or cancel at the minimum | Confirm the fold |
| 4 | `DEAL` | Ask the dealer for a card. Works at any time for anyone still in the hand. | | |

Betting presses only count from the player whose turn it is. Anyone else gets a
"Not your turn" message on the screen.

On the other screens:

- **Setup:** any puck's Button 2 or 3 changes the player count, and Button 1 starts the game.
  Player names are still typed on the keyboard.
- **Showdown:** the winner presses Button 1 to claim the pot. A different player still in the
  hand then presses Button 1 to agree or Button 3 to reject the claim.
- **End of hand:** any puck's Button 1 starts the next hand.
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

5. Run the game with puck input:

   ```
   python3 firmware/lcd_screen/lcd.py --rf --fullscreen
   ```

   `--rf` uses `/dev/ttyAMA0`; pass a port to use another one (`--rf /dev/ttyUSB0`).
   Add `--debug-rf` to print every message from the module.

The touchscreen buttons, keyboard and GPIO buttons still work alongside the pucks.

### Testing without hardware

```
cd firmware/lcd_screen
python3 test_puck_controls.py
```

### Full machine

`lcd.py` only tracks chips. The program that also shuffles and deals is in
[firmware/game](firmware/game/README.md). It runs on a simulated machine for now; the files that drive the
real motors are blank until the hardware is calibrated.

```
cd firmware
python3 -m game --simulate
```

There, Button 4 only asks for a card that failed to come out, and only until betting starts in that round.
