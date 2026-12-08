## What it does

Keeps the audio editor's zoom in two places where stock resets it:

- **Auditioning slices:** in SLICES trig mode, playing a slice from the trigs normally zooms the SLICE page out to fit the whole slice, losing a close-up of a marker. With ZOOM KEEP the zoom stays where you set it and the editor scrolls the slice start into view.
- **Switching tracks inside the editor:** each waveform page (**TRIM**, **SLICE**, **EDIT**) keeps its own zoom and place in time when you switch tracks or reopen the editor, instead of zooming back out to fit the whole sample. The first open after power-on still fits the whole sample as usual.

## How to use it

Nothing to set. Zoom in with encoder F on **TRIM**, **SLICE** or **EDIT**:

- Play slices from the trigs in SLICES trig mode: your zoom stays and each slice's start scrolls into view.
- Press another track key while the editor is open: each page keeps its own zoom (clamping the scroll position only if the new sample or slice would sit off-screen).
