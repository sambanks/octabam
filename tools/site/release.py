"""What the site and the web builder publish on this fork.

REMIXES is empty here: no upstream Sam manual. BUILDER_REMIXES drives the
web builder. SITE_MODULES are Ilia's own modules (with usage docs) — the only
module pages this Pages site generates.
"""

VERSION = "v0.4"
REMIXES = ()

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
    "TUNER",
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
