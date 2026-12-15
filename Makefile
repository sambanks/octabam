# octabam — a remixer for the Elektron Octatrack's OS: modules, each
# credited to its author, composed into one image from your own 1.40C.
#
# Every target here is a command that was previously an incantation to
# remember. The env-var flags are real and load-bearing; see `make help`.

SHELL   := /bin/bash
SYX     ?= downloads/extracted/OCTATRACK_OS1.40C.syx
EFT     := vendor/elektron-firmware-tool/elektron-firmware-tool
DSP_ASM := vendor/dsp56300/build/source/dsp_host/dsp_asm

# Stamped into the OS version field (max 10 chars) so the unit tells you which
# build it is running. Bump BUILD every time you flash: a unit whose version
# string you cannot map back to a commit is a unit you are guessing about.
# BUILD is the image's version AND the build tag the panel shows in every
# effect name (tools/build/build_bus.py). No trailing comment on the line:
# make keeps the spaces before a `#` and `make image` then splits its recipe.
BUILD   ?= 79
VERSION ?= OCTABAM$(BUILD)
# The name an image calls itself and its .RMX file's: `<REMIX> <BUILD>`
# (tools/remix/brain.py image_name), or RMX=NAME for `make rmx`
IMAGE_NAME = $(shell python3 tools/remix/brain.py image-name "$(notdir $(REMIX))" "$(BUILD)")

# Which modules the image carries. `make modules` lists what is available;
# remixes/<name>/remix.py is the selection. There is no default: a target
# that builds or checks an image takes REMIX=<name> (make modules lists
# them) and refuses without it. A gate that needs a particular image asks
# the registry for it by requirement (registry.fixture).
define need-remix
@test -n "$(REMIX)" || { echo "REMIX is unset: make $@ REMIX=<name>   (make modules lists them)"; exit 2; }
endef
# The gates that need the ColdFire port SKIP without it, so a run without
# the port is green without them (a fresh worktree's reach passed without
# verify_kits, 11 Oct 2026): the verify recipes refuse to start instead.
define need-port
@test -x out/emu/ot_emu || { echo "  [FAIL] $@: the ColdFire port is not built (make emu-cf); its gates would SKIP"; exit 2; }
endef
# The project the set gates (verify_set, verify_mode_defaults) run under the
# port: OT_PROJECT=<dir> on the command line, else the path in
# ~/.octabam_project (machine-local; card data never enters the repo).
# Without either, the two gates SKIP.
OT_PROJECT ?= $(shell cat $(HOME)/.octabam_project 2>/dev/null)
export OT_PROJECT

# The tools run on bare python3 (stdlib only). The ONE exception is the local
# ColdFire emulator (tools/emu/README.md), which needs `unicorn` from the uv-managed
# `.venv` (the `emu` extra). Prefer that venv when present, else bare python3 —
# where the emulator view degrades to "unavailable" and everything else works.
PY := $(shell [ -x .venv/bin/python3 ] && echo .venv/bin/python3 || echo python3)
# The machine's own architecture (Darwin: the kernel's answer, the same
# under Rosetta; elsewhere uname). check_shards.host_arch() is the same probe.
HOST_ARCH := $(shell if [ "$$(uname -s)" = Darwin ] && [ "$$(sysctl -n hw.optional.arm64 2>/dev/null)" = 1 ]; then echo arm64; else uname -m; fi)

.DEFAULT_GOAL := help

# ---------------------------------------------------------------- toolchain --

.PHONY: setup
setup: ## Build the vendored tools (idempotent); needs the system tools from setup-mac or setup-linux
	scripts/setup.sh

.PHONY: setup-mac setup-linux setup-windows
setup-mac: ## macOS: brew install the system tools, then make setup
	scripts/setup-mac.sh
setup-linux: ## Debian/Ubuntu/WSL2: apt install the system tools, build the m68k-elf toolchain, then make setup
	scripts/setup-linux.sh
setup-windows: ## Native Windows is not supported: WSL2, then make setup-linux
	scripts/setup-windows.sh

.PHONY: os
os: ## Download the official Elektron OS (you supply your own copy)
	scripts/fetch-os.sh

.PHONY: recon
recon: ## Unpack + static recon -> out/raw/section_3_MAIN_OS.bin
	scripts/analyze.sh

# -------------------------------------------------------------------- build --

.PHONY: bus
bus: ## THE build: one server per core, cross-core bus -> out/mainos_bus.bin
	$(need-remix)
	@test -f out/raw/section_3_MAIN_OS.bin || { echo "missing out/raw/section_3_MAIN_OS.bin (the stock OS every build reads) -- run 'make os' then 'make recon'"; exit 1; }
	REMIX=$(REMIX) BUILD=$(BUILD) XBUS=1 SPEC=1 python3 tools/build/build_bus.py

.PHONY: bus-plain
bus-plain: ## Build without specialization (both servers on both cores)
	$(need-remix)
	REMIX=$(REMIX) python3 tools/build/build_bus.py

.PHONY: rmx
rmx: ## REMIX SWITCH: the build as an .RMX for /BRAIN/REMIXES/ on the card -> out/<NAME>.RMX (RMX=NAME, 15 characters; default <REMIX> <BUILD>). make image writes one too
	$(need-remix)
	@# The image names itself (BRAIN's heading, REMIX SWITCH's RUNNING row), so
	@# the build is told the name the file gets. Recursive, because the name
	@# must be set for `bus` itself.
	RMXNAME="$(if $(RMX),$(RMX),$(IMAGE_NAME))" $(MAKE) --no-print-directory bus REMIX=$(REMIX)
	python3 tools/build/make_rmx.py out/mainos_bus.bin "$(if $(RMX),$(RMX),$(IMAGE_NAME))"

.PHONY: rmx-stock
rmx-stock: ## REMIX SWITCH: your stock 1.40C MAIN OS as out/STOCK 1.40C.RMX (switch back to stock without flashing)
	@test -f out/raw/section_3_MAIN_OS.bin || { echo "missing out/raw/section_3_MAIN_OS.bin -- run 'make os' then 'make recon'"; exit 1; }
	python3 tools/build/make_rmx.py out/raw/section_3_MAIN_OS.bin "STOCK 1.40C"

.PHONY: image
image: bus ## Repack the build into a card-flashable .bin (see docs/guide/BUILDING.md); BUILD=N is required
	$(need-remix)
	@test "$(origin BUILD)" != "file" || { echo "make image needs BUILD=N (the version the panel shows; bump it every flash)"; exit 1; }
	@test -f $(SYX) || { echo "missing $(SYX) — run 'make os'"; exit 1; }
	@test -x $(EFT) || { echo "missing $(EFT) — run 'make setup'"; exit 1; }
	EFT_EMIT_CONTAINER=out/elek_$(BUILD).bin $(EFT) \
	  -i $(SYX) -c 3 out/mainos_bus.bin \
	  -V $(VERSION) -o out/OCTATRACK_OS1.40C_$(VERSION).syx
	@test -f out/elek_$(BUILD).bin || { echo; \
	  echo "  the .syx was written but no container came out: $(EFT) was built WITHOUT"; \
	  echo "  tools/patches/elektron-firmware-tool.patch (EFT_EMIT_CONTAINER)."; \
	  echo "  Fix: rm -rf vendor/elektron-firmware-tool; make setup; make image REMIX=$(REMIX) BUILD=$(BUILD)"; exit 1; }
	python3 tools/build/make_bin.py out/elek_$(BUILD).bin \
	  -o out/OCTATRACK_$(VERSION).bin
	python3 tools/build/make_rmx.py out/mainos_bus.bin "$(IMAGE_NAME)"
	@echo
	@echo "  card image: out/OCTATRACK_$(VERSION).bin"
	@echo "  MIDI image: out/OCTATRACK_OS1.40C_$(VERSION).syx"
	@echo "  REMIX SWITCH: out/$(IMAGE_NAME).RMX (/BRAIN/REMIXES/ on the card; MAIN MENU > BRAIN boots it without flashing)"
	@echo "  -> docs/guide/BUILDING.md before you write either to hardware."

.PHONY: webpatch
webpatch: ## Web builder: patches + manifest for every official remix -> out/web (BUILD=N is required; tools/web/publish.py)
	@test "$(origin BUILD)" != "file" || { echo "make webpatch needs BUILD=N"; exit 1; }
	python3 tools/web/publish.py --build $(BUILD)

# ------------------------------------------------- audition without flashing --

.PHONY: render
render: ## Build the DEV image and render the bus locally (no hardware)
	$(need-remix)
	REMIX=$(REMIX) DEV=1 XBUS=1 SPEC=1 python3 tools/build/build_bus.py
	python3 tools/harness/send_probe.py --mem out/dsp/mem_dev_A.mem --layout RS

.PHONY: render-delay
render-delay: ## Build the DELAY hatch (all 3 servers real) and render BusDelay locally
	$(need-remix)
	@# No SPEC: a SPEC dump has no delay in payload A (id 0x06 -> SEND alias);
	@# send_probe refuses to run a D layout against one. The delay lives at
	@# P:0x04000 outside the donor region (appended to the .mem dump), so the
	@# full shimmer reverb fits as the downstream sink.
	REMIX=$(REMIX) DEV=1 XBUS=1 python3 tools/build/build_bus.py
	python3 tools/harness/send_probe.py --mem out/dsp/mem_dev_A.mem --layout DS

.PHONY: render-rig
render-rig: bus ## Render ALL EIGHT TRACKS on both cores (the real image, tracks 1-4 on B, 5-8 on A). TRACKS=T1=D,T2=S,.. STEMS=dir
	$(need-remix)
	@# tools/harness/rig_render.py --help for --project/--set/--stem/--skew. The
	@# image is this remix's `make bus`; both payloads are dumped from it.
	python3 tools/harness/rig_render.py --image out/mainos_bus.bin --remix $(REMIX) \
	  $(if $(TRACKS),--tracks "$(TRACKS)",--tracks "T1=D,T2=S,T3=S,T4=S,T5=R,T6=S,T7=S,T8=S" --set T2:-VRB=100 --set T3:-DEL=100 --set T6:-VRB=100 --set T7:-DEL=80 --set T1:-VRB=100) \
	  $(if $(STEMS),--stems $(STEMS),--stems out/test_audio --seconds 4) $(RIGARGS)

.PHONY: verify-two-core
verify-two-core: ## Two-core gate: servers on their REAL cores == the DEV hatch, bit for bit, and under 4 skews (~1 min)
	python3 tools/verify/verify_two_core.py

.PHONY: emu-live
emu-live: ## Play the remix on the port: screen (popups included) + panel in a window; OT_PROJECT or ~/.octabam_project
	$(need-remix)
	python3 tools/emu/live.py $(REMIX)

# The virtual front panel (Tim Hastie's octa-panel, tools/panel/README.md):
# the remix on the port with sound, in a browser. The card is a file that
# persists (out/cards/<project>.img, created once from the project, then
# booted as it is): what the unit SAVEs stays. The SET DATE/TIME dialog is
# closed with YES by the server.
PANEL_PORT ?= 8563
PANEL_CARD ?= out/cards/$(notdir $(patsubst %/,%,$(OT_PROJECT))).img
.PHONY: panel
panel: ## The virtual front panel: REMIX on the port with sound at localhost:8563 (PANEL_PORT), a persistent card under out/cards; OT_PROJECT or ~/.octabam_project
	$(need-remix)
	@test -n "$(OT_PROJECT)" || { echo "make panel needs a project: OT_PROJECT=<dir> or a path in ~/.octabam_project"; exit 1; }
	REMIX=$(REMIX) XBUS=1 SPEC=1 BUILD=$(BUILD) python3 tools/build/build_bus.py
	@mkdir -p out/cards
	cp out/mainos_bus.bin out/panel_$(REMIX).bin
	$(PY) tools/panel/panel_server.py --image out/panel_$(REMIX).bin --project "$(OT_PROJECT)" \
	  --card "$(PANEL_CARD)" --port $(PANEL_PORT) $(PANELARGS)

.PHONY: panel-app
panel-app: ## Build the panel's macOS app (out/Virtual Panel.app; File > Open Firmware Image for a remix)
	bash tools/panel/app/build.sh

.PHONY: emu-cf
emu-pgo: ## Build the PGO + LTO port for this tree's sources into the shared store (minutes, once per source state; needs OT_PROJECT) and install it
	$(PY) tools/emu/port_store.py pgo
	$(PY) tools/emu/port_store.py install

.PHONY: emu-pgo
emu-get: ## The ColdFire port for this tree's sources from the shared store (tools/emu/port_store.py): built once per source state for every worktree, copied into out/emu
	$(PY) tools/emu/port_store.py install
	./out/emu/ot_emu --image $(if $(IMAGE),$(IMAGE),out/raw/section_3_MAIN_OS.bin) >/dev/null

.PHONY: emu-get
emu-cf: ## Build and run the headless ColdFire machine (tools/emu/ot_emu) -- boots to the RTOS handoff
	@# --fresh: a cache configured from another source path makes cmake
	@# refuse rather than rebuild.
	@# The host's own architecture, explicitly: an Intel-Homebrew cmake
	@# (/usr/local/bin) configures x86_64 and the port then runs under
	@# Rosetta -- 4.19 s to the handoff against 3.55 s native (17 Sep 2026).
	@# HOST_ARCH asks the kernel: under an Intel-Homebrew python3 `uname -m`
	@# itself says x86_64 (6 Oct 2026, every shard of a reach run).
	cmake --fresh -B out/emu -S tools/emu/ot_emu -DCMAKE_OSX_ARCHITECTURES=$(HOST_ARCH) >/dev/null
	cmake --build out/emu -j8 >/dev/null
	$(PY) tools/verify/reach.py --stamp-port
	./out/emu/ot_emu --image $(if $(IMAGE),$(IMAGE),out/raw/section_3_MAIN_OS.bin)

.PHONY: frames
frames: ## Replay a project in the port: which frames ran long, and what ran in them (PROJECT=dir [SCRIPT= IMAGE= BUILD_LOG= DSP=1 AUDIO=0 MKII=1 BANK=])
	@[ -n "$(PROJECT)" ] || { echo "make frames PROJECT=<project dir> [SCRIPT=keys.script] ..."; exit 2; }
	PATH="$(HOME)/.local/m68k-elf/bin:$$PATH" $(PY) tools/emu/frames.py "$(PROJECT)" $(if $(SCRIPT),--script "$(SCRIPT)") \
		$(if $(IMAGE),--image "$(IMAGE)") $(if $(BUILD_LOG),--build-log "$(BUILD_LOG)") $(if $(DSP),--dsp) \
		$(if $(filter 0,$(AUDIO)),--no-audio) $(if $(MKII),--mkii) $(if $(BANK),--bank $(BANK))

.PHONY: verify-one-bus
verify-one-bus: ## THE ONE AUX BUS on both cores: chain, each host's print, WET passthrough, T8 refusal, no station sends (~2 min)
	python3 tools/verify/verify_one_bus.py

verify-knobs: ## KNOB CLICK CENSUS: every continuous knob of the rig fixture's DSP modules moved mid-render, block-rate steps in dBFS (~1 min)
	$(PY) tools/verify/verify_knob_clicks.py

.PHONY: verify-midi
verify-midi: ## Local check of note->PITCH interval (DNOTE override, ~40 s)
	python3 tools/verify/verify_midi.py

.PHONY: midi-flash
midi-flash: ## RECOVERY: flash a .syx over MIDI (Startup Menu). make midi-flash PORT=A SYX=downloads/extracted/OCTATRACK_OS1.40C.syx
	@test -n "$(SYX)" || { echo "usage: make midi-flash PORT=A SYX=<file.syx>  (OT: Startup Menu -> TRIG 3 -> READY TO RECEIVE)"; exit 1; }
	$(PY) tools/hw/midi_flash.py $(PORT) $(SYX)
PORT ?= A

.PHONY: port-compare
port-compare: ## One part under the firmware (ot_emu) and under rig_render on the same input: make port-compare PROJECT=dir [IMAGE=out/mainos_bus.bin] [PCARGS='--tone out/o9d/kickAB_late.wav']
	$(need-remix)
	@test -n "$(PROJECT)" || { echo "usage: make port-compare PROJECT=out/o9d/proj_t1eqA [IMAGE=out/mainos_bus.bin REMIX=octabam-bus] [PCARGS=...]"; exit 1; }
	python3 tools/harness/port_compare.py --project $(PROJECT) --remix $(REMIX) $(if $(IMAGE),--image $(IMAGE)) $(PCARGS)

.PHONY: reverb
reverb: ## Render a wav through BusVerb: make reverb IN=loop.wav [ARGS='-p WET=80']
	@test -n "$(IN)" || { echo "usage: make reverb IN=loop.wav [ARGS='--wet --mode all']"; exit 1; }
	python3 tools/harness/render_reverb.py $(IN) $(ARGS)

# ------------------------------------------------------ measure and verify --

.PHONY: cycles
cycles: ## Cycle cost per effect against the measured per-core budget
	$(need-remix)
	REMIX="$(REMIX)" python3 tools/build/cycle_count.py

.PHONY: benchmark-reverbs
benchmark-reverbs: ## Stock spring/plate/dark vs Mini Verb: eight instances, all controls, all trigger splits
	python3 tools/harness/benchmark_reverbs.py --verify $(REVERBARGS)

.PHONY: verify-miniverb
verify-miniverb: ## Mini Verb: both cores, isolation, dirty memory, buffer guards and audio gates
	python3 tools/verify/verify_miniverb.py

.PHONY: compare-vintageverb
compare-vintageverb: ## macOS: render installed VintageVerb default vs Mini Verb (run verify-miniverb first)
	python3 tools/harness/compare_vintageverb.py

.PHONY: stock-labels
stock-labels: ## Re-ask the emulated firmware what every stock select prints -> tools/remix/stock_labels.json
	$(PY) tools/build/stock_labels.py

.PHONY: modmap
modmap: ## DSP module load map — which bytes land at which P address
	python3 tools/build/dsp_modmap.py

.PHONY: verify
verify: verify-shared verify-remix ## The remix-independent gates, then the selected remix's own (schema.Gate; tools/verify/module_gates.py)

# REMIXES: the remixes a run covers (default: the selected one). `make reach
# RUN=1` runs verify-shared ONCE with every reached remix, then check-remix
# per remix: the selftest, the knob census and the isolated module gates
# that build their own image (remix_arg=False) do not depend on the remix,
# and 25 checks used to repeat them 25 times (27 Sep 2026, ~3 h serially).
REMIXES ?= $(REMIX)
# MODULES: comma-separated module keys. Set, the shared half runs only
# those modules' module gates and knob census (`make reach` sets it for a
# module change: the other modules' shared gates are what they were); the
# per-remix half (check-remix, verify-remix) runs its floor and the module
# gates of every module those keys reach (module_gates.reached()).
MODULES ?=
.PHONY: verify-shared
verify-shared: ## The gates that do not depend on the remix: ledger selftest, slots, replaces, docs, settings and locks, the remixer draws, label_fmt, knob census, remix-independent module gates (REMIXES="a b"; SHARED_PART=rest|modules runs one half: CI gives each its own runner)
	$(PY) tools/verify/card_retention.py run -- $(MAKE) -j1 --no-print-directory verify-shared-impl SHARED_PART=$(SHARED_PART)

ifneq ($(filter-out rest modules,$(SHARED_PART)),)
$(error SHARED_PART is rest or modules, not $(SHARED_PART))
endif

.PHONY: verify-shared-impl verify-shared-rest-impl verify-shared-modules-impl
verify-shared-impl: $(if $(filter modules,$(SHARED_PART)),,verify-shared-rest-impl) $(if $(filter rest,$(SHARED_PART)),,verify-shared-modules-impl)

verify-shared-rest-impl:
	@test -n "$(REMIXES)" || { echo "REMIXES is unset: make $@ REMIXES=\"<name> ...\"   (make modules lists them)"; exit 2; }
	$(need-port)
	$(PY) tools/verify/step.py --cards python3 tools/remix/selftest.py
	$(PY) tools/verify/step.py --cards python3 tools/verify/verify_slots.py
	$(PY) tools/verify/step.py --cards python3 tools/verify/verify_replaces.py --static
	$(PY) tools/verify/step.py --cards python3 tools/verify/verify_docs.py
	$(PY) tools/verify/step.py --cards python3 tools/remix/brain.py check
	$(PY) tools/verify/step.py --cards $(PY) tools/verify/verify_remixer.py
	$(PY) tools/verify/step.py --cards python3 tools/build/label_fmt.py
	@# The knob click census: every continuous knob of the rig fixture's DSP
	@# modules moved mid-render, plus the garbage-start gate. Builds its own
	@# fixture (registry.fixture); remix-independent.
	$(PY) tools/verify/step.py --cards $(PY) tools/verify/verify_knob_clicks.py $(if $(MODULES),--modules "$(MODULES)",--sample)

verify-shared-modules-impl:
	@test -n "$(REMIXES)" || { echo "REMIXES is unset: make $@ REMIXES=\"<name> ...\"   (make modules lists them)"; exit 2; }
	$(need-port)
	@# Isolated module gates that take no remix: each renders its module on
	@# a scratch image it builds itself, or checks an author's oracle. Run
	@# once for the union of the modules across REMIXES.
	BUILD=$(BUILD) $(PY) tools/verify/step.py --cards $(PY) tools/verify/module_gates.py --shared $(REMIXES) $(if $(MODULES),--modules "$(MODULES)",) $(if $(MODULE_GATES_ONLY),--only-script "$(MODULE_GATES_ONLY)",) $(if $(MODULE_GATES_SKIP),--skip-script "$(MODULE_GATES_SKIP)",)

.PHONY: verify-remix
verify-remix: ## The selected remix's own gates: dirty state, init regs, DRAM boot, labels, its module gates, menu, the set under the port, USB
	$(PY) tools/verify/card_retention.py run -- $(MAKE) -j1 --no-print-directory verify-remix-impl

.PHONY: verify-remix-impl
verify-remix-impl:
	$(need-remix)
	$(need-port)
	@# verify_dirty_state builds the remix's image itself (verify-shared and
	@# verify_character leave theirs at out/mainos_bus.bin): a module started
	@# from a garbage instance block must be silent on silence -- the unit's
	@# RAM is not zeroed.
	$(PY) tools/verify/step.py --cards python3 tools/verify/verify_dirty_state.py $(REMIX)
	$(PY) tools/verify/step.py --cards python3 tools/verify/verify_init_regs.py $(REMIX)
	$(PY) tools/verify/step.py --cards python3 tools/verify/verify_dsp_forms.py $(REMIX)
	$(PY) tools/verify/step.py --cards python3 tools/verify/verify_cf_forms.py $(REMIX)
	REMIX=$(REMIX) $(PY) tools/verify/step.py --cards python3 tools/verify/verify_dram_boot.py
	@# The three ColdFire-port checks need the .venv (make emu-setup). Without
	@# it they SKIP; with it a failure FAILS (until 16 Sep 2026 `|| echo SKIP`
	@# swallowed every exit code, and verify_mode_names had been failing since
	@# image 27 behind a SKIP line).
	@if [ -x .venv/bin/python3 ]; then \
	  $(PY) tools/verify/step.py --cards .venv/bin/python3 tools/verify/verify_labels.py $(REMIX) && \
	  $(PY) tools/verify/step.py --cards .venv/bin/python3 tools/verify/verify_mode_names.py $(REMIX) && \
	  $(PY) tools/verify/step.py --cards .venv/bin/python3 tools/verify/verify_hidden.py $(REMIX); \
	else echo "  [SKIP] labels / mode names / hidden engines: no .venv (make emu-setup)"; fi
	@# The module gates that take the remix (remix_arg=True) and build or
	@# read its image; the remix-independent ones ran in verify-shared.
	REMIX=$(REMIX) BUILD=$(BUILD) $(PY) tools/verify/module_gates.py $(REMIX) --stage isolated --remix-only $(if $(MODULES),--modules "$(MODULES)",)
	@# The isolated gates build their own remixes over mainos_bus.bin.
	@# Restore the selected image before inspecting its chooser tables.
	$(MAKE) bus REMIX=$(REMIX)
	REMIX=$(REMIX) $(PY) tools/verify/step.py --cards python3 tools/verify/verify_menu.py
	@# No stock effect id taken over without `replaces`, on this image (the
	@# registry half ran in verify-shared).
	$(PY) tools/verify/step.py --cards python3 tools/verify/verify_replaces.py --image $(REMIX)
	@# A real project on the built image under the ColdFire port (ids, page-2
	@# delivery, chain audio, the main out); SKIPs without OT_PROJECT (above).
	python3 tools/verify/verify_set.py $(REMIX)
	@# The image-stage module gates read the selected image (and, TEMPO BUS,
	@# the card verify_set staged). Rebuilt first: the set gate leaves its own
	@# build at out/mainos_bus.bin.
	$(MAKE) bus REMIX=$(REMIX)
	@# The USB device model against the built image: stock's MSC function on
	@# every image, the MIDI and audio functions when the remix carries them.
	REMIX=$(REMIX) $(PY) tools/verify/step.py --cards python3 tools/verify/verify_usb.py
	REMIX=$(REMIX) BUILD=$(BUILD) $(PY) tools/verify/module_gates.py $(REMIX) --stage image $(if $(MODULES),--modules "$(MODULES)",)

.PHONY: verify-roll
verify-roll: ## Prove an alternate REVERB engine is bit-identical: make verify-roll CAND=cand.asm [REF=modules/busverb/reverb_server.asm]
	@test -n "$(CAND)" || { echo "usage: make verify-roll CAND=<candidate.asm> [REF=modules/busverb/reverb_server.asm]"; exit 1; }
	python3 tools/verify/verify_roll.py $(CAND) $(if $(REF),--ref $(REF))

.PHONY: verify-spectrum-ident
verify-spectrum-ident: ## Prove a rewritten Spectrum is bit-identical to a saved reference: make verify-spectrum-ident SAVE=1 on the tree you trust, then make verify-spectrum-ident
	python3 tools/verify/verify_spectrum_ident.py $(if $(SAVE),ref,check)

.PHONY: verify-ident
verify-ident: ## Prove a rewritten FX1 station is bit-identical across a knob matrix: make verify-ident MOD=character SAVE=1 on the tree you trust, then make verify-ident MOD=character
	@test -n "$(MOD)" || { echo "usage: make verify-ident MOD=<spectrum|character|modulation> [SAVE=1]"; exit 1; }
	python3 tools/verify/verify_ident.py $(MOD) $(if $(SAVE),ref,check)

.PHONY: verify-delay
verify-delay: ## Prove an alternate DELAY engine is bit-identical: make verify-delay CAND=modules/busdelay/delay_new.asm
	@test -n "$(CAND)" || { echo "usage: make verify-delay CAND=modules/busdelay/delay_new.asm [REF=modules/busdelay/delay_server.asm]"; exit 1; }
	python3 tools/verify/verify_delay.py $(CAND) $(if $(REF),--ref $(REF))

.PHONY: verify-bus
verify-bus: ## Prove a bus-layout change is behaviour-preserving. STAMP FIRST: make verify-bus SAVE=1
	@# Deliberately NOT part of `make check`. The hashes cover the whole
	@# render -- reverb engine, delay engine and bus together -- so any
	@# voicing change fails it for a reason that has nothing to do with the
	@# bus. It is an on-demand gate around one edit, like verify-roll:
	@#   make verify-bus SAVE=1     <- on the tree you trust, BEFORE the edit
	@#   ...make the bus change...
	@#   make verify-bus            <- every case bit-identical (the tool prints the count)
	@# Needs the DEV hatch: the gate's whole point is exercising layouts that
	@# carry BOTH servers, and only the hatch has a real delay in payload A.
	@# Remix `bus` always: both servers, neither locked (a rig remix's locked
	@# servers render every layout that moves them dry).
	REMIX=bus DEV=1 XBUS=1 python3 tools/build/build_bus.py >/dev/null
	python3 tools/verify/verify_bus.py $(if $(SAVE),--save) $(if $(SELFTEST),--selftest)

.PHONY: check
.PHONY: check-remixes
check-remixes: ## The per-remix half for REMIXES="a b c", JOBS=4 worktrees at a time (out/shards/<i>, each its own port build; logs in out/check_shards/)
	@test -n "$(REMIXES)" || { echo "REMIXES is unset: make $@ REMIXES=\"<name> ...\"   (make modules lists them)"; exit 2; }
	BUILD=$(BUILD) $(PY) tools/verify/check_shards.py --jobs $(or $(JOBS),4) $(if $(filter 0,$(CACHE)),--no-cache,) $(REMIXES)

.PHONY: check-remix-gates
check-remix-gates: ## One remix's per-remix half, one gate per job over JOBS=4 worktrees (the wall is the longest gate, not the list; OT_PROJECT as for check-remix)
	$(need-remix)
	BUILD=$(BUILD) $(PY) tools/verify/check_shards.py --by-gate --jobs $(or $(JOBS),4) $(REMIX)

check: ## Everything that can be checked without hardware (the set gates run under the port when OT_PROJECT or ~/.octabam_project names a project)
	$(PY) tools/verify/card_retention.py run -- $(MAKE) -j1 --no-print-directory check-impl

.PHONY: check-impl
check-impl: bus cycles verify
	@# A diagnostic gate can shell out to build_bus.py with its own env
	@# (BURN=1 among them) and each run overwrites out/mainos_bus.bin.
	@# Left alone, `make check` finishes by leaving a probe build at the
	@# shipping artifact's path, all green. Rebuild so the file on disk
	@# is the one the checks were about.
	@$(MAKE) --no-print-directory bus >/dev/null
	@echo
	@echo "  all runnable checks passed (a [SKIP] line above names what did not run); out/mainos_bus.bin restored to the shipping build"

.PHONY: check-shared
check-shared: verify-shared ## The remix-independent half of make check, once for REMIXES="a b c" (make reach RUN=1 uses it)

.PHONY: check-remix
check-remix: ## The per-remix half of make check: build, cycles and the remix's own gates
	$(PY) tools/verify/card_retention.py run -- $(MAKE) -j1 --no-print-directory check-remix-impl

.PHONY: check-remix-impl
check-remix-impl: bus cycles verify-remix
	$(need-remix)
	@$(MAKE) --no-print-directory bus >/dev/null
	@echo
	@echo "  $(REMIX): all runnable per-remix checks passed (a [SKIP] line above names what did not run); out/mainos_bus.bin restored to the shipping build"

# Full local evidence; ordinary check remains useful for development.
# STRESS_SOURCE copies a private project and generates the remix's stress fixture.
.PHONY: accept
accept: ## Strict local acceptance + JSON report: REMIX=<one>, or REMIXES="a b c" with the remix-independent half once, JOBS=n their per-remix halves over n worktrees (OT_PROJECT or STRESS_SOURCE required)
	@test -n "$(REMIXES)" || { echo "REMIX is unset: make $@ REMIX=<name>, or REMIXES=\"<name> ...\"   (make modules lists them)"; exit 2; }
	BUILD="$(BUILD)" python3 tools/verify/acceptance.py --remix $(REMIXES) $(if $(STRESS_SOURCE),--stress-source "$(STRESS_SOURCE)",) $(if $(JOBS),--jobs $(JOBS),) $(ACCEPTARGS)

.PHONY: verify-docs
verify-docs: ## The rendered tables are current and every link between tracked files resolves (no firmware; CI runs it)
	python3 tools/verify/verify_docs.py

.PHONY: lint
lint: ## Syntax and undefined names under the Python floor (pyproject.toml [tool.ruff]; needs ruff: uvx ruff, pip install ruff)
	$(if $(shell command -v ruff),ruff,uvx ruff) check .

.PHONY: test-acceptance
test-acceptance: ## Firmware-free tests of the acceptance runner and the reach classifier
	python3 -m unittest discover -s tools/verify/tests -p 'test_*.py' -v

BASE ?= origin/main

.PHONY: identity
identity: ## Which remixes' images this branch moved: every remix built from BASE (a kept worktree under out/identity/base) and from this tree, compared byte for byte
	python3 tools/verify/image_identity.py --base $(BASE)
.PHONY: reach
reach: ## The gates this branch's changes reach (the diff against BASE=origin/main), QUICK by default (the carrying remixes, no identity or accept, a shard per free gate slot (at least 2), nice 10); FULL=1 every gate at full speed; TESTS=1 includes remixes/test/ and remixes/community/; RUN=1 runs them, KEEP=1 every one then a table, JOBS=n the per-remix work over n worktrees
	$(PY) tools/verify/reach.py --base $(BASE) $(if $(FULL),--full,) $(if $(TESTS),--tests,) $(if $(RUN),--run,) $(if $(KEEP),--keep-going,) $(if $(JOBS),--jobs $(JOBS),) $(if $(filter 0,$(CACHE)),--no-cache,) $(REACHARGS)

.PHONY: modules
modules: ## List the module index and the available remixes
	python3 tools/remix/index.py

.PHONY: docs
docs: ## Render README.md's module table and remixes/README.md from the manifests and the selections
	python3 tools/remix/index.py --write

.PHONY: remix
remix: ## The remixer: swap effects in and out, dial + hear them, build the image
	$(PY) tools/remix/app.py

# After tools/patches/dsp56300.patch changes: put the vendored tree back to
# its pin and apply the current patch (setup.sh only applies it to a fresh
# clone). Reverts every tracked edit under vendor/dsp56300/source -- any
# local instrumentation there goes with it.
.PHONY: dsp-repatch
dsp-repatch: ## Re-apply tools/patches/dsp56300.patch to vendor/dsp56300 (reverts its tracked edits), rebuild dsp_asm/dsp_host, check the one-word move
	@test ! -L vendor || { echo "dsp-repatch: vendor/ is a symlink to another checkout's: this would rewrite it for every worktree; run it from the main checkout"; exit 3; }
	git -C vendor/dsp56300 checkout -- source
	git -C vendor/dsp56300 apply "$(CURDIR)/tools/patches/dsp56300.patch"
	cmake --build vendor/dsp56300/build --target dsp56kDisassemble dsp_asm dsp_host -j8
	@$(MAKE) --no-print-directory check-asm
	@echo "now rebuild the port against it: make emu-cf"

.PHONY: check-asm
check-asm: ## dsp_asm is the patched assembler: the one-word displaced move (0257de), a data-ALU op with an XY move (f4f9ea); prints the binaries' architecture
	@echo "dsp_asm/dsp_host architecture: $$(file -b $(DSP_ASM) | sed 's/^Mach-O 64-bit executable //; s/^ELF 64-bit LSB [a-z ]*, //; s/,.*//') / $$(file -b $(dir $(DSP_ASM))dsp_host | sed 's/^Mach-O 64-bit executable //; s/^ELF 64-bit LSB [a-z ]*, //; s/,.*//'); host $$(if [ "$$(uname -s)" = Darwin ] && [ "$$(sysctl -n hw.optional.arm64 2>/dev/null)" = 1 ]; then echo arm64; else uname -m; fi)"
	@t=$$(mktemp -d); printf '\tmove x:(r7+$$15),a\n' > $$t/m.asm; \
	  if $(DSP_ASM) -in $$t/m.asm -org 0 -list | grep -q 0257de; then echo "dsp_asm: the one-word displaced move (0257de)"; \
	  else echo "dsp_asm does not emit the one-word displaced move (0257de)"; rm -rf $$t; exit 1; fi; \
	  printf '\tmac x1,y0,b x:(r1)+,x1 y:(r7)+,y0\n' > $$t/m.asm; \
	  if $(DSP_ASM) -in $$t/m.asm -org 0 -list 2>/dev/null | grep -q f4f9ea; then echo "dsp_asm: a data-ALU op with an XY move (f4f9ea)"; \
	  else echo "dsp_asm does not encode mac x1,y0,b x:(r1)+,x1 y:(r7)+,y0 as f4f9ea (make dsp-repatch)"; rm -rf $$t; exit 1; fi; rm -rf $$t

# What CI runs (.github/workflows/ci.yml). No stock OS, no project, no
# hardware: each target fetches the vendored trees at their pins
# (scripts/vendor.sh) and builds from them.
.PHONY: ci-dsp
ci-dsp: ## CI: dsp56300 at its pin + our patch, built; upstream's test runner; check-asm
	scripts/vendor.sh dsp56300
	cmake -S vendor/dsp56300 -B vendor/dsp56300/build -DCMAKE_BUILD_TYPE=Release
	cmake --build vendor/dsp56300/build --target dsp56kDisassemble dsp_asm dsp_host dsp56kTestRunner -j
	@# The runner logs every JIT'd instruction (`_log@` lines): ~160,000 lines
	@# per run. Kept in out/dsp56kTestRunner.log; the last 40 other lines print,
	@# the last 300 on failure.
	@mkdir -p out
	@vendor/dsp56300/build/source/dsp56kTestRunner/dsp56kTestRunner > out/dsp56kTestRunner.log 2>&1; rc=$$?; \
	  if [ $$rc -ne 0 ]; then grep -v '^_log@' out/dsp56kTestRunner.log | tail -300; exit $$rc; fi; \
	  echo "dsp56kTestRunner: $$(wc -l < out/dsp56kTestRunner.log) log lines in out/dsp56kTestRunner.log, last 40 other lines:"; \
	  grep -v '^_log@' out/dsp56kTestRunner.log | tail -40
	@$(MAKE) --no-print-directory check-asm

# rtos, dsp and repitch-* read the stock OS and return 0 without it, so
# they are excluded by name rather than counted as passes.
.PHONY: ci-emu
ci-emu: ## CI: build the ColdFire port (tools/emu/ot_emu) and run its unit tests that need no stock OS
	scripts/vendor.sh mc68k dsp56300
	@$(MAKE) --no-print-directory ci-emu-tree

# ci-emu without fetching: the build and the tests, into out/emu-ci of this
# tree, against the vendor/ already here. What `make reach RUN=1` runs in a
# worktree, where scripts/vendor.sh is refused (vendor/ is shared).
.PHONY: ci-emu-tree
ci-emu-tree:
	cmake -S tools/emu/ot_emu -B out/emu-ci -DCMAKE_BUILD_TYPE=Release
	cmake --build out/emu-ci -j
	ctest --test-dir out/emu-ci --output-on-failure -E '^(rtos|dsp|repitch-stock|repitch-patch)$$'

.PHONY: ci
ci: lint test-acceptance verify-docs ci-dsp ci-emu ## Everything CI runs, locally
	@# The gate list only, as the CI job prints it: `make reach RUN=1` runs
	@# `make ci` when the Makefile or the workflow changes, and an inherited
	@# RUN=1 made this reach run the whole list again, recursively.
	$(MAKE) reach RUN= KEEP= JOBS= FULL=

.PHONY: emu-setup
emu-setup: ## Provision the remixer deps (unicorn + textual) into .venv via uv
	uv sync --extra emu
	@echo "remixer ready — 'make remix' (tools/emu/README.md for the emulator view)"
	@echo "Tier-0 (emu_bringup) uses the EMAC-fixed Unicorn when it is built: make emu-unicorn"

# A Unicorn whose ColdFire EMAC multiplies like the MCF5445x (stock 2.1.4
# halves every fractional-mode product -- RTOS_FORK section 10.16). Builds it
# from the PyPI sdist + tools/patches/unicorn_emac_fractional.patch into
# .venv/lib/unicorn-emac, where emu_bringup picks it up. The .venv's Python
# must be the host's native architecture (arm64 on Apple silicon): the
# script checks.
.PHONY: emu-unicorn
emu-unicorn: ## Build the EMAC-fixed Unicorn library for Tier-0 (needs cmake)
	@arch=$$($(PY) -c 'import platform; print(platform.machine())'); host=$$(uname -m); \
	  if [ "$$arch" != "$$host" ]; then echo "$(PY) is $$arch on a $$host host -- recreate .venv with a native Python first (uv python install; uv sync --extra emu)"; exit 1; fi
	scripts/build_unicorn.sh

# The card: build a FAT16 image from a project directory, boot, mount it with
# the firmware's own storage stack and load the project (tools/emu/README.md, "The card").
#   make emu-card PROJECT=~/octa/backups/<snapshot>/<project> [SET=OCTABAM NAME=RIG]
PROJECT ?=
SET ?= OCTABAM
NAME ?=
.PHONY: emu-card
emu-card: ## Boot with an emulated CF card holding PROJECT and load it
	@test -n "$(PROJECT)" || { echo "usage: make emu-card PROJECT=<project dir> [SET=..] [NAME=..]"; exit 1; }
	$(PY) tools/emu/emu_card.py --project "$(PROJECT)" --set "$(SET)" $(if $(NAME),--name "$(NAME)",)

# -------------------------------------------------------------------- misc --

.PHONY: disasm
disasm: ## Open radare2 on the decompressed ColdFire MAIN OS
	scripts/disasm.sh

.PHONY: ghidra
ghidra: ## One Ghidra project: the MAIN OS and both DSP payloads (out/ghidra). GHIDRA=<install dir> [IMAGE=out/mainos_bus.bin]; tools/ghidra/README.md
	python3 tools/ghidra/ot_ghidra.py import $(if $(GHIDRA),--ghidra $(GHIDRA)) $(if $(IMAGE),--image $(IMAGE))

.PHONY: ghidra-install
ghidra-install: ## A copy of a stock Ghidra 12.1.4 with the DSP56300 module and the ColdFire EMAC patch. GHIDRA=<stock install> [GHIDRA_DEST=dir]
	@test -n "$(GHIDRA)" || { echo "usage: make ghidra-install GHIDRA=<stock Ghidra 12.1.4 install> [GHIDRA_DEST=dir]"; exit 1; }
	tools/ghidra/install.sh $(GHIDRA) $(GHIDRA_DEST)

.PHONY: evidence
evidence: ## Every module's proof level, then the modules whose sources changed after their unit run
	python3 tools/build/evidence.py
	python3 tools/build/evidence.py stale

.PHONY: symbols
symbols: ## Build out/symbols.sqlite (addresses, names, sizes, doc citations): make symbols [REMIX=] ; then tools/build/sym.py
	python3 tools/build/symdb.py build $(if $(REMIX),--remix $(REMIX))

.PHONY: where
where: ## Every doc paragraph citing one ColdFire address + a disasm window. make where A=0x40004d40 [N=128]
	@test -n "$(A)" || { echo "usage: make where A=0x40004d40 [N=bytes]"; exit 1; }
	python3 tools/build/where.py $(A) $(if $(N),-n $(N))

.PHONY: clean
clean: ## Remove build products (keeps downloads/ and vendor/)
	rm -rf out/dsp out/mainos_bus*.bin out/elek_*.bin out/OCTATRACK_*

.PHONY: help
help: ## Show this help
	@echo "octabam — a remixer for the Octatrack's OS"
	@echo
	@awk 'BEGIN {FS = ":.*?## "} /^[a-zA-Z_-]+:.*?## / \
	  {printf "  \033[36m%-12s\033[0m %s\n", $$1, $$2}' $(MAKEFILE_LIST)
	@echo
	@echo "Cold start:  read README.md, then  make setup && make os && make recon && make modules"
	@echo "Modules:     make modules      the index, the compatibility matrix, the remixes"
	@echo "             make check REMIX=<name>   build + every gate for one selection"
	@echo "             make remix        compose a selection interactively"
