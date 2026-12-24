# Head board protocol (draft 1)

The head board is an RP2350. It draws the face, moves the antennas (and later the neck) and reads the head sensors. The main computer in the base says *what* it wants. The board decides how to draw and move it, so nothing stutters when the main computer is busy.

**Link:** USB serial. One command per line, plain ASCII, ends with a newline, 200 characters at most. You can drive it by hand from any terminal.

**Status:** design only. `smile`, `say`, `level` and the other face commands below already work in `face.py`, which this board will replace. Nothing here has run on an RP2350 yet.

## Commands to the head

| Command | What it does |
|---|---|
| `smile` `neutral` `listen` `think` `stuck` | Resting face. Stays until changed |
| `left` `right` | Arrows: about to turn |
| `talk <seconds>` | Mouth moves, then back to the resting face |
| `level <0..1>` | Mouth opening from live speech, many times a second |
| `say <text>` | Show words |
| `show <name>` | Show a picture from the SD card |
| `diag <key> <value>` | Set one line of the diagnostics page |
| `diag` | Show the diagnostics page |
| `log <text>` | Add a line to the console. Does not change what is on screen |
| `warn <text>` `error <text>` | Same, in yellow or red |
| `console` | Show the console. Any face command goes back |
| `console clear` | Empty it |
| `light <0..100>` | Screen as a lamp |
| `dim <0..100>` | Face brightness |
| `off` | Dark screen |
| `ant <left> <right> [ms]` | Antenna angles in degrees, and how long to take |
| `mood <name>` | Face and antennas together: `happy` `curious` `sad` `surprised` `sleepy` |
| `neck <degrees> [ms]` | Later, once there is a neck motor |
| `limp` | Motors let go |
| `ping` | Answer with `ok ping` |
| `version` | Firmware version |
| `update` | Restart ready for new firmware, so nobody has to open the head |

Every command except `level`, `log`, `warn` and `error` is answered with `ok <command>` or `err <command> <reason>`.

## Messages from the head

| Message | When |
|---|---|
| `hello <version>` | At power-up |
| `tilt <degrees>` | Head angle, 10 times a second |
| `tap <1 or 2>` | Someone tapped |
| `lux <value>` | Room light, when it changes |
| `env <celsius> <humidity> <hPa>` | Once a minute |
| `fault <part> <reason>` | A motor is stuck or hot, a sensor is missing |

## The console

A plain scrolling text screen for when something is wrong.

- **It is always recording.** The board keeps the last 500 lines, shown or not, so the lines from *before* a problem are still there.
- **It works when the main computer doesn't.** If the board is showing `stuck`, a double tap on the head brings up the console, and another one goes back.
- **The board adds its own lines:** power-ups, faults, bad commands, and when the main computer went quiet and came back.
- **Size:** 47 letters by 14 lines, laid out to fit inside the oval mouth. Long lines wrap.
- **Time:** each line starts with minutes and seconds since power-up. Send `time <hh:mm:ss>` once to use the real time.
- **SD card:** if there is one, the same lines are saved to it.
- Never send passwords or keys to it. It is a screen on a robot's face.

## Rules the board keeps by itself

1. **It never freezes with a happy face.** Two seconds without any command, and it shows `stuck`. The main computer sends `ping` when it has nothing else to say.
2. **Motors have limits here, not in the main computer:** angle, speed and current. An antenna that is held or blocked goes limp and reports a fault.
3. **After a restart** it shows a neutral face and leaves the motors limp until it is told to move them.
4. **The SD card is optional.** Faces and letters live in the board's own memory.
5. **A bad line is ignored** and answered with `err`. It never stops the face.
