# Game mode

Stops keys from doing something by accident while you play. Status: built, not tested on hardware.

## What it does

| Part | Effect |
|---|---|
| Windows key | Does nothing. Works with the Mac layout too. |
| Combos and tap dance | Combos pause. Tap dance keys send their single-tap key at once, without the waiting time. |
| 2.4 GHz | The link stays awake, so the first key after a pause has no delay. This uses more battery. Deep sleep waits 60 minutes instead of the set time. |

Each part has its own switch on the app's page **Games**. The switches are saved on the keyboard.

## Switching it on

- **By itself:** while the PC app runs, it looks at the program in front. Games are found through the list Windows keeps for its Game Bar and through the folders of the game shops (Steam, Epic, GOG, EA, Ubisoft, Riot, Xbox). Nothing of this leaves your PC.
- **By hand:** Fn+G. The G key flashes green for on, red for off. Your choice counts until another program comes to the front.

The app needs the cable or the paired screen Bluetooth to reach the keyboard. Without both, use Fn+G.

## Your games

Add a game to the list to give it its own settings, or to say that a program is not a game (switch "Game mode" off there).

- **SOCD:** the saved setting, on, or off in this game. It uses the [key pairs](socd.md) of the same page.
- **Steering:** see [smooth steering](smooth-steering.md).

Counter-Strike 2 removes players from official matches for SOCD help. OpenZoom switches it off there by itself. Other games have their own rules: check them before you use SOCD online.

## For developers

`zd_game.c`; settings report id 10 (`zd_game.h`). The app's part is in `pc-app/openzoom_app/games.py`. What the app asks for stays in RAM. PC test: `tests/game`.
