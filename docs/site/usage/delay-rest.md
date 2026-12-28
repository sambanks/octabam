This module frees CPU time on tracks whose stock DELAY is silent. The stock
firmware moves every track's delay memory in and out each frame, whatever
effect the track uses. A track rests when it has no DELAY, or when its DELAY
has SEND at 0 and its echoes have faded for 4 seconds. During those 4 seconds,
the silence check skips groups of zero samples to save CPU time.
A resting track skips that work, leaving more room for FLEX voices and
the ColdFire machines.
Turning SEND up brings the delay back at once. What a resting track leaves
out lies below −120 dBFS, so the sound does not change. It adds no panel
controls.
