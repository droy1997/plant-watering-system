# Wiring

Pin positions are for the 38-pin ESP32 board, held **USB at the bottom**, counting
pins from the top. Check each one against the label printed on the board as you wire.

## Overview

```
5V supply (+) ---+--- relay board DC+
                 +--- ESP32 Vin
                 +--- COM1 -> COM2 -> ... -> COM8   (short jumper wires between relays)

5V supply (-) ------- relay board DC- ---- ground bus
                                             +--- ESP32 GND
                                             +--- pump 1..8 (-)

relay N:      NO -> pump N (+)              (NC unused)
ESP32 GPIO -> relay board IN1..IN8          (trigger jumper on High)
pot switch N: COM -> ESP32 GND, NO -> ESP32 GPIO   (NC unused)
```

## Power

The 5V supply has two wires. **+** feeds everything that needs 5V; **-** joins every ground.

- **DC+** on the relay board: the supply's + wire, twisted together with a wire to COM1.
  Then short wires COM1 -> COM2 -> ... -> COM8, so all relays share the 5V feed.
- **ESP32 Vin** (left side, 19th, the bottom pin): to the + side, either soldered to the
  supply's + wire before DC+, or as a third wire into DC+ if it fits snugly.
- **DC-** on the relay board: the supply's - wire, twisted with a wire to the ground bus.
- **Ground bus:** about 5 cm of stripped solid wire with each ground wire soldered along
  it. On it: the DC- wire, one ESP32 GND, and the - wire of all 8 pumps. Cover it with
  heat shrink or tape.
- **ESP32 GND:** right side 1st or 7th, or left side 14th. The ESP32 must share ground with
  the relay board, or the IN signals won't switch the relays reliably.
- If the relay board has a **JD-VCC** jumper, leave it on.

Don't solder wire ends that go into screw terminals; twist the strands and tighten firmly.

## Pumps

Each pump's **+** goes to the **NO** terminal of its relay; its **-** goes to the ground bus.
Solder and heat-shrink every joint, keep all joints above the waterline, and keep the tank
below the pots.

## Pins

| Plant | Relay input | Pump pin | Where | Pot switch pin | Where |
|---|---|---|---|---|---|
| 1 | IN1 | GPIO16 | right 12th | GPIO4 | right 13th |
| 2 | IN2 | GPIO17 | right 11th | GPIO13 | left 15th |
| 3 | IN3 | GPIO18 | right 9th | GPIO26 | left 10th |
| 4 | IN4 | GPIO19 | right 8th | GPIO27 | left 11th |
| 5 | IN5 | GPIO21 | right 6th | GPIO32 | left 7th |
| 6 | IN6 | GPIO22 | right 3rd | GPIO33 | left 8th |
| 7 | IN7 | GPIO23 | right 2nd | GPIO5 | right 10th |
| 8 | IN8 | GPIO25 | left 9th | GPIO15 | right 16th |

Relay inputs use female-to-female Dupont jumpers; no soldering needed.

Skip right 4th and 5th (TX0, RX0): they carry USB serial. Don't use GPIO0, GPIO2 or GPIO12
for switches: they decide how the ESP32 boots. GPIO5 and GPIO15 are boot pins too, but a
switch to GND is harmless on them; ESPHome's warning about them is expected.

## Pot switches

One roller-lever switch under each pot, placed so the pot's weight holds the lever down.
Each has three terminals; use two:

- **COM** -> ground. Run one ground wire along the rack and connect every switch's COM to
  it; connect that wire to a free ESP32 GND pin (or the ground bus).
- **NO** -> the plant's pot switch pin from the table.
- **NC** unused.

No resistors: the firmware turns on the ESP32's internal pull-ups. Pot present = lever
pressed = pin pulled to GND. A change only counts after it holds for 2 s, so a wobble
doesn't stop a pump.

## Testing, in order

1. **Pot switches**, before connecting relays or pumps. Open the web page and press and
   release each lever; the matching plant's *Pot* should follow within about 2 s.
2. **Relays**, still without pumps. Hold a plant's lever down (or put its pot in place),
   press **Water now** for 3 s and listen for the matching relay to click on and off.
   Lifting the pot mid-run should click it off.
3. **Pumps.** Wire them, then calibrate each line: with tubes in their real positions, run
   each pump for 10 s into a measuring cup to get ml per second. Set each plant's seconds
   to the target ml divided by that rate.
4. **Dry run.** Watch the first scheduled run: every pot gets the right amount, nothing
   leaks, and the Discord message matches.
