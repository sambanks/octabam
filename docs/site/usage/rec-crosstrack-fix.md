**REC CROSS-TRACK FIX** corrects a stock OS 1.40C bug where reading, viewing, or
saving an actively recording track buffer (`RECORDING1`–`RECORDING8`) drops to
`0` frames whenever a different track is selected on the front panel.

With this fix installed, inspecting an active `RECORDING1`–`RECORDING8` take in
the Audio Editor, saving it with `SAVE THIS RECORDING`, or resampling it live on
another track with **GRANULAR** keeps reading the active recording continuously
while you switch tracks on the panel. It adds no menus or settings.
