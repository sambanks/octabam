Reclaims the 9.42 MiB of delay memory that stock OS 1.40C reserves for tracks
1 to 7. Stock DELAY then works on track 8 only. It suits a bus rig where
tracks 1 to 7 send to the bus delay and reverb instead.

Tracks 1 to 7 skip the stock delay's startup clear and per-frame memory
transfers from the first audio frame onward, reducing CPU and memory-bus load
while passing dry audio unchanged. Track 8 keeps its full 4-second stock Echo
Freeze DELAY, and rests automatically once SEND is at 0 and its echoes have
faded for 4 seconds.

When paired with [stems.md](stems.md), multitrack stem recording places its
8 MiB streaming buffer inside the reclaimed delay memory instead of taking
pages from the sample pool, freeing 8 MiB (1,366 pages) of extra Flex and
recorder sample memory. It adds no panel controls.

## Limits

- Stock DELAY produces echoes on track 8 only. The FX2 list still offers it on
  the other tracks. Tracks 1 to 7 pass dry audio
  through the stock delay stage, even if a saved Part still assigns stock DELAY
  to one of those tracks.
- Cannot be combined with [delay-rest.md](delay-rest.md) (whose track-8 rest
  behaviour it already includes) or [tapeecho.md](tapeecho.md) (which uses each
  track's delay memory).
