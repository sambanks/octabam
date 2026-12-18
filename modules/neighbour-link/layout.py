"""NEIGHBOUR SRC SETUP LINK switch; stock machine name and routing stay intact."""

# Runtime reads native Part + 0x1ec + 30 * track. Each byte must be claimed
# and checked against other modules that reuse dormant NEIGHBOUR fields.
LINK_PART_OFFSET = 0x1EC
TRACK_STRIDE = 30
LINK_OFF, LINK_ON = 0, 1

OPS = (
    (0x400D350C, "2d2d2d000000", "4c494e4b0000", "LINK toggle"),
    (0x400D3536, "00", "00", "LINK default off"),
    (0x400D3554, "00000000", "00000000", "LINK native switch"),
    (0x400D3584, "00000080", "00000002", "LINK native switch"),
    (0x400D35B4, "00000000", "4003c14c", "LINK native switch"),
    (0x400D35E4, "00000000", "40046f10", "LINK native switch"),
    (0x400D3660, "00000000", "01000000", "LINK control mask"),
)
