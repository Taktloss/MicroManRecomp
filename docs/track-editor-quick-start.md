# Track editor: your own track in five minutes

[Deutsch](strecken-editor-kurz.md) · Everything in detail (German): [full guide](strecken-editor.md)

![The editor with the example Tortenschlacht: from above on the left, in 3D beside it, the values on the right](bilder/track-editor.png)

You need the game, set up and running, and your own disc of Micro Maniacs (PAL, SLES-01921).

## 1. Start

Choose "Track editor" in the main menu of the game. The editor opens in your browser.

On Linux you can also double-click `Strecken-Editor.desktop`, or run `python3 -m tools.mmtrack edit` in the folder of the
game. The first time, the editor asks for the `.cue` of your disc, the folder
of the game and a folder for your tracks; from the main menu the first two are already filled in. Choose the language at the top right. Beside it you
choose how many settings are shown: "Simple", "Normal" or "Expert". This never changes the track.

## 2. Begin with an example

"Open" shows finished examples. A click makes a copy that you can drive and change. Tortenschlacht (the cake) is the easiest one.
"New" begins with an empty oval instead.

## 3. Change it

| You want | Do this |
|---|---|
| Move the road | drag a point |
| A new bend | double-click the road to add a point, then drag it |
| Hills | click the point and type its height on the right; from "Normal" on you can also drag it in the height profile below |
| A bridge | drag the road across itself, then press "Build a bridge" below |
| A half pipe | click the point where it begins and choose the shape "Half pipe" on the right (from "Normal" on); for high sides make the road about 1600 wide |
| Race on jet skis | "New", then the jet ski template |
| Obstacles, trees, houses | "Add obstacle" or "Add decoration", then click on the map |
| Another surface, your own pictures | click the picture beside the floor or wall on the right |
| Undo | Ctrl+Z |

Switch to "3D" or "Both" at the top. "Ride" shows the lap with the camera of the game. Red messages below are errors: click one to
jump to the place.

## 4. Drive

"Drive" builds the track and starts the game right in a race on it.

## 5. Put it into the game

1. Press "Install in the game".
2. Switch the track on in the main menu of the game.
3. In time trial or versus, press **L1 or R1** for the page with your tracks.

Switch on the [HD textures](hd-texturen.md) to see your own pictures sharp.

## What is in the folders

```
My track/                    your track folder, this is what the editor works on
├── track.json               the road, decoration, surfaces
├── editor.json              state of the editor
├── menue.png                your picture for the track selection (optional)
├── textures/
│   └── eigene/              your pictures
└── paket/                   made when you build
    ├── <id>/1.0.0/          the finished track for the game
    └── <id>-hd/             your pictures in full size
```

A track package for the [Android app](../README.md#android-app) is a ZIP that ends in `.psxmod`:

```
My track.psxmod
├── manifest.toml            name, place in the track selection, matching disc
├── assets/                  the finished track with name, outline and menu picture
└── hd/                      pictures in full size (only the Android app uses them)
```

"As a file" puts it into the folder `paket` of the track. If you have several tracks you choose which go in; a package with several
lies in the folder of your tracks, and each track is switched on by itself. Copy it to the other device and add it there in the start
menu under "My tracks". The start menu on a PC does not take the pictures in `hd/`; "Install in the game" is the better way there.

## Passing tracks on

**Do not pass on finished packages:** they also hold data from your disc. You may pass on the track folder without `paket` if you have
the right to share its pictures and it is not a converted track of the game. Others build it with their own disc.
