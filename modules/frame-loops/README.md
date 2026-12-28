# FRAME LOOPS

FRAME LOOPS reduces the time the ColdFire spends playing samples and
checking for parameter changes. It runs automatically in Octabam, Octabam
Verbs and Octabam Bus.

## How it works

- The sample renderer copies 24 bytes at a time into two local buffers.
  Each copy takes six longword moves. The shared copy routine still handles
  Part writes and other callers.
- With retriggering off, the renderer can use the requested sample count
  directly when the count is 1 to 16 and the step is 1 to 134,217,727.
  Their product fits in a positive signed longword. Other chunks use the
  original subtraction loop, including chunks shortened by a retrigger.
- Forward playback of 16-bit stereo samples expands four stereo frames at
  a time. The last one to three frames are read individually.
- Each track has eight counters for smoothing changes to groups of four
  parameters. When all eight counters are negative the parameter values
  stay put. A zero or positive counter keeps the entire track on the
  original smoothing path.

<!-- no-screen: These loops have no controls or display changes. -->
