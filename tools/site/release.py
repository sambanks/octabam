"""Published manuals and this fork's web builder remixes.

REMIXES keeps the upstream manual pages available. BUILDER_REMIXES selects the
single Ilia image offered by this fork's web builder.
"""

VERSION = "v0.4"
REMIXES = ("octabam", "octabam-verbs", "octabam-bus")

# Web builder offers this only. Other remixes/ entries stay for local flash.
BUILDER_REMIXES = (
    "ilia-all",
)

# Module keys authored by Ilia — documented on this site.
SITE_MODULES = (
    "VOID",
    "RESONATOR",
    "SHATTER",
    "STUTTR",
    "CX OSC",
    "SCOPE",
    "COPY PROJECT",
    "SEQ",
    "PERSISTENT BUFFERS",
    "RND NAME",
)

# Single image: everything listed here. No matrix / selector on the builder page.
BUILDER_ALWAYS_ON = (
    "PATTERN MUTE",
    "FRAME GUARD",
    "REMOTE",
    "SCOPE",
    "COPY PROJECT",
    "DARK REV",
    "CX OSC",
    "SEQ",
    "PERSISTENT BUFFERS",
    "RND NAME",
    "VOID",
    "RESONATOR",
    "SHATTER",
    "SIDECHAIN_COMPRESSOR",
)

BUILDER_FEATURE_ROWS = ()

BUILDER_FEATURES = {
    "ilia-all": {"VOID", "RESONATOR", "SHATTER"},
}
