# How Parasang is built

One page for people. The details, module by module, are in [agents/architecture.md](agents/architecture.md).

```
            qt/            the window: the only code that knows Qt
             │
          pages/           what each page shows, and what a click does
         ╱   │   ╲
  scenes/  timer/  online/     the themes  |  the time  |  account, groups, sync
     │
   art/                    the pixel font, colours, drawing

  system/                  per system: paths, login, install, updates, sounds, icon
```

**Arrows only point down.** Everything outside `qt/` is plain Python and works without a window. So a test can run the timer with a clock that goes backwards, and draw a theme into plain bytes. A test reads all imports and fails if this breaks.

## What happens in a second

1. The window looks at the clock and asks the timer page what to show.
2. The page asks the timer (`timer/focus.py`), which knows how long you worked, paused or were away.
3. The scene gets that moment and draws the whole picture, with rectangles only.
4. The window compares it with the picture before and paints what changed. If nothing did, nothing is painted.

## Where the data is

Two JSON files: `time.json` for your time, `data.json` for the settings. They are written in one step, so a crash leaves the old file or the new one, never half. Fields we don't know are kept. A file that can't be read is set aside, never overwritten.

## How an update stays safe

The new version is made ready next to the one in use, and tried on a copy of the data. Then two folders swap names. For its first minute the new one is on trial: if it crashes, the one before comes back by itself. A test stops this at every single step, once by killing it and once with a full disk.

## The server

It is optional and has its own folder, `server/`: sign-in, groups, sync and the help site. The app never needs it. See [server/README.md](../server/README.md).
