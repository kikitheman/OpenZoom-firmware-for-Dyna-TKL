# Smooth steering

For racing games, with normal switches. The keyboard shows up as an Xbox controller too, and your driving keys work that controller: holding A or D turns the wheel gradually instead of jumping to full lock. **Cable only.** Status: built, not tested on hardware.

## Setting it up

1. PC app, page **Games**: switch on **Show the keyboard as an Xbox controller too**. The keyboard disconnects for a moment.
2. Press **Try it here** and hold your driving keys: the bars should move.
3. Switch on **Steering** for your game in the list above. Or press Fn+J in any game (the J key flashes green for on, red for off).

While steering is on, all keys with a job work the controller and do not type. Press Fn+J when you want to chat.

## The keys

| Key | Default | What it does |
|---|---|---|
| Left, Right | A, D | Turn the wheel. If both are held, the newer one counts. |
| Throttle, Brake | W, S | Right and left trigger. They go down gradually. |
| Precision | Left Shift | While held, the wheel turns slower, only to a smaller angle, and stays there. For long gentle curves. |
| Full pedal | Left Ctrl | Held with throttle or brake: that pedal goes to the floor at once |
| Controller buttons | Space = A, E = B, Q = X, R = Y ... | 14 buttons, each with a key of your choice |

A key has one job. If you give it a new one, it leaves the old one.

## The settings

| Setting | Meaning |
|---|---|
| Middle to full lock | How long a held key takes to turn all the way |
| Gentle start | 0 % turns steadily. More starts slowly and gets faster, so short taps turn less. Full lock takes the same time. |
| Back to the middle | How fast the wheel straightens after you let go |
| Catching a slide | The speed when you steer against the present turn, until you let go of the key |
| Largest angle | Less than 100 % makes full lock impossible |
| Angle with the precision key | Where the wheel stops while that key is held |
| Skip the dead zone | Many games ignore the first bit of the stick or trigger. The wheel then starts behind it. Raise it until a short tap just moves the car. |

**Settings for:** all games, or one game from your list with its own settings.

## Less steering at high speed

Up to 60 km/h you get the full angle. From there it goes down evenly to your value at 200 km/h. The app has to run, and the game has to share its speed:

| Game | What to do |
|---|---|
| Assetto Corsa, Assetto Corsa Competizione, Assetto Corsa EVO | Nothing |
| Forza Horizon, Forza Motorsport | Switch on **Data Out**, address 127.0.0.1, port 20777 |
| BeamNG.drive | Options, Other, Protocols, **OutGauge**: 127.0.0.1, port 20777 |
| Live for Speed | OutGauge, 127.0.0.1, port 20777 |
| DiRT Rally 2.0 | In `hardware_settings_config.xml`: UDP on, `extradata="3"`, 127.0.0.1, port 20777 |

The app only listens on your own PC. In other games the setting does nothing.

## Limits

- Windows uses its own Xbox driver for it. On Linux the driver goes by known product numbers, so the controller is probably not recognised there.
- Rumble is ignored.
- Some online games have rules about input devices. Check them.

## For developers

`zd_steer.c` (keys, settings), `zd_steer_core.h` (arithmetic), `zd_xpad.c` and `zd_xpad_core.h` (the controller on USB), settings report id 11 (`zd_steer.h`). App: `games.py`, `telemetry.py`.

The controller is an extra USB interface behind QMK's, only while the setting is on. It has the interface numbers and the 20-byte report of Xbox 360 compatible controllers. Windows finds its driver through the compatible ID "XUSB10" (Microsoft OS descriptor 1.0), so the keyboard keeps its own USB numbers. Windows remembers per product version whether a device has such a descriptor, so the version number differs while the controller is on.

PC tests: `tests/steer`, `tests/game`, `pc-app/tests/test_games.py`, `test_telemetry.py`, `test_qt_games.py`.
