# LOCKS and NEIGHBOR LINK

LOCKS provides sixteen audio parameter snapshots. Empty pads are silent and green;
assigned pads are red, and the last played pad is yellow. Hold CUE and turn an
encoder to edit the selected pad; press an encoder with CUE held to remove its
lock. Hold a pad with REC to copy, STOP to paste, or PLAY to clear.
Live recording writes the played locks to sequencer steps. LOCKS requires KITS
and STORE; Kit save/reload, clone, clipboard and undo include its snapshots.

**Before enabling LINK:** it replaces the neighbour's trig masks. Disabling
LINK leaves the copied sequence in place. Copy the pattern first if you need
to preserve the original neighbour sequence. Length and scale stay independent.

NEIGHBOR LINK adds LINK OFF/ON to stock NEIGHBOR SRC SETUP. With LINK enabled,
the neighbour follows the preceding source track's trigs; each track retains
its own parameter locks. Linked chains follow the first unlinked source.
LOCKS pad playback, clipboard and recording operate on the linked group.
LINK defaults off and preserves native NEIGHBOR audio routing.

![LOCKS in the audio trig-mode selector](../../img/locks/trig-mode.png)

![NEIGHBOR SRC SETUP with LINK](../../img/neighbour-link/setup.png)
