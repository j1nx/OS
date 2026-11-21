SHELL := /bin/bash
.SHELLFLAGS := -o pipefail -c

BUILDDIR := $(shell pwd)
BUILDROOT := $(BUILDDIR)/buildroot
BUILDROOT_EXTERNAL := $(BUILDDIR)/buildroot.external
DEFCONFIG_DIR := $(BUILDROOT_EXTERNAL)/configs
PORTABLE_CONFIG_DIR := $(DEFCONFIG_DIR)/portables

# Centralized generated output root.
# Layer 1 remains the Buildroot O= root.
LAYER1_OUTPUT ?= $(BUILDDIR)/buildroot.output

# Layer 2 Runtime Buildroot O=.
LAYER2_OUTPUT ?= $(LAYER1_OUTPUT)/runtime

# Shared output locations.
PORTABLES_OUTPUT := $(LAYER1_OUTPUT)/portables
LOG_DIR := $(LAYER1_OUTPUT)/logs

# Separate mkosi output root.
MKOSI_OUTPUT := $(BUILDDIR)/mkosi.output

# Dynamic parallelism for the PPD-enabled Layer 2 build.
LAYER2_JOBS := $(shell nproc 2>/dev/null || getconf _NPROCESSORS_ONLN 2>/dev/null || echo 1)

# Respect an existing GNU Make jobserver; otherwise use all available CPUs.
LAYER2_PARALLEL_FLAGS = $(if $(findstring j,$(filter-out --%,$(MAKEFLAGS))),,-j$(LAYER2_JOBS))

# The generic Buildroot O= override remains available for generic targets.
ifeq ($(origin O), command line)
ifeq ($(filter /%,$(O)),)
override O := $(BUILDDIR)/$(O)
endif
else
O := $(LAYER1_OUTPUT)
endif

HOST_IMAGE := $(MKOSI_OUTPUT)/openvoiceos_1.raw

TARGETS := $(notdir $(patsubst %_defconfig,%,$(wildcard $(DEFCONFIG_DIR)/*_defconfig)))
TARGETS_CONFIG := $(notdir $(patsubst %_defconfig,%-config,$(wildcard $(DEFCONFIG_DIR)/*_defconfig)))

################################################################################

SILENT := $(findstring s,$(word 1, $(MAKEFLAGS)))

define print
	$(if $(SILENT),,$(info $1))
endef

COLOR_STEP := $(shell tput smso 2>/dev/null)
COLOR_WARN := $(shell (tput setab 3; tput setaf 0) 2>/dev/null)
TERM_RESET := $(shell tput sgr0 2>/dev/null)

# The generic ovos_runtime Buildroot target must use the Layer 2 output.
define BUILD_OUTPUT_FOR_TARGET
$(if $(filter ovos_runtime,$1),$(LAYER2_OUTPUT),$(O))
endef

################################################################################

.NOTPARALLEL:

# Clean commands form a small command language. In this mode, selector words
# must never fall through to normal build targets.
.PHONY: clean
CLEAN_GOALS := $(filter clean,$(MAKECMDGOALS))
ifneq ($(CLEAN_GOALS),)
ifneq ($(firstword $(MAKECMDGOALS)),clean)
$(error Use 'clean' as the first goal, for example: make clean portable all)
endif
ifneq ($(words $(CLEAN_GOALS)),1)
$(error Specify 'clean' exactly once)
endif

CLEAN_SELECTOR_GOALS := $(filter-out clean,$(MAKECMDGOALS))
ifneq ($(strip $(IMAGE)),)
ifneq ($(firstword $(CLEAN_SELECTOR_GOALS)),portable)
$(error IMAGE is only valid with 'make clean portable IMAGE=<id>')
endif
endif
shquote = '$(subst ','"'"',$(1))'
CLEANER = LAYER1_OUTPUT=$(call shquote,$(LAYER1_OUTPUT)) \
          LAYER2_OUTPUT=$(call shquote,$(LAYER2_OUTPUT)) \
          MKOSI_OUTPUT=$(call shquote,$(MKOSI_OUTPUT)) \
          python3 "$(BUILDROOT_EXTERNAL)/scripts/clean-outputs.py"

ifneq ($(filter-out all host runtime portable,$(CLEAN_SELECTOR_GOALS)),)
$(error Invalid clean selector: $(CLEAN_SELECTOR_GOALS))
endif

ifeq ($(strip $(CLEAN_SELECTOR_GOALS)),)
# Bare `make clean` is the full clean, same as `make clean all`.
clean:
	$(MAKE) --no-print-directory clean runtime
	$(MAKE) --no-print-directory clean host

else ifeq ($(strip $(CLEAN_SELECTOR_GOALS)),all)
ifneq ($(words $(CLEAN_SELECTOR_GOALS)),1)
$(error Use 'make clean all' without additional selectors)
endif
clean:
	$(MAKE) --no-print-directory clean runtime
	$(MAKE) --no-print-directory clean host

else ifeq ($(strip $(CLEAN_SELECTOR_GOALS)),runtime)
clean:
	$(MAKE) --no-print-directory clean portable all
	$(CLEANER) runtime

else ifeq ($(strip $(CLEAN_SELECTOR_GOALS)),host)
clean:
	$(CLEANER) host

else ifeq ($(firstword $(CLEAN_SELECTOR_GOALS)),portable)
ifneq ($(words $(CLEAN_SELECTOR_GOALS)),1)
ifneq ($(words $(CLEAN_SELECTOR_GOALS)),2)
$(error Usage: make clean portable IMAGE=<id> or make clean portable all)
endif
endif
ifeq ($(words $(CLEAN_SELECTOR_GOALS)),2)
ifneq ($(word 2,$(CLEAN_SELECTOR_GOALS)),all)
$(error Usage: make clean portable IMAGE=<id> or make clean portable all)
endif
ifneq ($(strip $(IMAGE)),)
$(error Do not specify IMAGE when cleaning all portables)
endif
clean:
	$(CLEANER) portable all
else
ifeq ($(strip $(IMAGE)),)
$(error Specify IMAGE=<id>, or use 'make clean portable all')
endif
clean:
	$(CLEANER) portable $(call shquote,$(IMAGE))
endif

else
$(error Invalid clean selector: $(CLEAN_SELECTOR_GOALS))
endif

.PHONY: $(CLEAN_SELECTOR_GOALS)
$(CLEAN_SELECTOR_GOALS):
	@:

else
.PHONY: default all help buildroot-help \
        layer1-config layer1-build layer1 \
        layer2-config layer2-build layer2 runtime-manifests \
        layer3-build layer3 mkosi-image mkosi-subimage \
        image distribute distribution-image \
        vm vm-ssh $(TARGETS) $(TARGETS_CONFIG)

# Preserve the old no-argument behavior: a plain `make` builds the default
# Buildroot output. Use `make all` for the complete OVOS distribution image.
default:
	@mkdir -p "$(LOG_DIR)"
	$(MAKE) -C "$(BUILDROOT)" O="$(O)" BR2_EXTERNAL="$(BUILDROOT_EXTERNAL)" 2>&1 | tee "$(LOG_DIR)/buildroot_output.txt"

################################################################################
# Generic Buildroot targets (preserved)

.DEFAULT:
	$(call print,$(COLOR_STEP)=== Falling back to Buildroot target '$@' ===$(TERM_RESET))
	$(MAKE) -C "$(BUILDROOT)" O="$(O)" BR2_EXTERNAL="$(BUILDROOT_EXTERNAL)" "$@"

$(TARGETS_CONFIG): %-config:
	@OUTPUT="$(call BUILD_OUTPUT_FOR_TARGET,$*)"; \
	if [ -f "$$OUTPUT/.config" ] && ! grep -Fq 'BR2_DEFCONFIG="$(DEFCONFIG_DIR)/$*_defconfig"' "$$OUTPUT/.config"; then \
		echo "ERROR: Output directory '$$OUTPUT' is already configured for a different Buildroot defconfig." >&2; \
		echo "Refusing to overwrite its configuration." >&2; \
		echo "Use a separate O= directory, or explicitly review and run the appropriate layer config target." >&2; \
		exit 1; \
	fi
	$(call print,$(COLOR_STEP)=== Using $*_defconfig ===$(TERM_RESET))
	$(MAKE) -C "$(BUILDROOT)" O="$(call BUILD_OUTPUT_FOR_TARGET,$*)" BR2_EXTERNAL="$(BUILDROOT_EXTERNAL)" "$*_defconfig"

$(TARGETS): %: %-config
	$(call print,$(COLOR_STEP)=== Building Buildroot target $@ ===$(TERM_RESET))
	@mkdir -p "$(LOG_DIR)"
	$(MAKE) $(if $(filter ovos_runtime,$@),$(LAYER2_PARALLEL_FLAGS)) -C "$(BUILDROOT)" O="$(call BUILD_OUTPUT_FOR_TARGET,$@)" BR2_EXTERNAL="$(BUILDROOT_EXTERNAL)" 2>&1 | tee "$(LOG_DIR)/buildroot_$@_output.txt"

buildroot-help:
	$(MAKE) -C "$(BUILDROOT)" O="$(O)" BR2_EXTERNAL="$(BUILDROOT_EXTERNAL)" help

################################################################################
# Layer 1 — Host

layer1-config:
	$(MAKE) -C "$(BUILDROOT)" O="$(LAYER1_OUTPUT)" BR2_EXTERNAL="$(BUILDROOT_EXTERNAL)" rpi4_defconfig

# Add the config target only when .config is absent at Makefile parse time.
# Keeping this as a Make prerequisite avoids a nested make inside a shell
# conditional, which is especially important when inspecting targets with -n.
ifeq ($(wildcard $(LAYER1_OUTPUT)/.config),)
LAYER1_CONFIG_PREREQUISITE := layer1-config
endif

layer1-build: $(LAYER1_CONFIG_PREREQUISITE)
	@if [ ! -f "$(LAYER1_OUTPUT)/.config" ]; then \
		echo "ERROR: Layer 1 .config is still missing after configuration." >&2; \
		exit 1; \
	fi
	@if ! grep -Fq 'BR2_DEFCONFIG="$(DEFCONFIG_DIR)/rpi4_defconfig"' "$(LAYER1_OUTPUT)/.config"; then \
		echo "ERROR: $(LAYER1_OUTPUT)/.config is not configured for rpi4_defconfig." >&2; \
		echo "Run 'make layer1-config' explicitly after reviewing the current configuration." >&2; \
		exit 1; \
	fi
	@mkdir -p "$(LOG_DIR)"
	$(MAKE) -C "$(BUILDROOT)" O="$(LAYER1_OUTPUT)" BR2_EXTERNAL="$(BUILDROOT_EXTERNAL)" 2>&1 | tee "$(LOG_DIR)/buildroot_layer1_output.txt"

layer1: layer1-build

################################################################################
# Layer 2 — OVOS Runtime

layer2-config:
	$(MAKE) -C "$(BUILDROOT)" O="$(LAYER2_OUTPUT)" BR2_EXTERNAL="$(BUILDROOT_EXTERNAL)" ovos_runtime_defconfig

ifeq ($(wildcard $(LAYER2_OUTPUT)/.config),)
LAYER2_CONFIG_PREREQUISITE := layer2-config
endif

layer2-build: $(LAYER2_CONFIG_PREREQUISITE)
	@if [ ! -f "$(LAYER2_OUTPUT)/.config" ]; then \
		echo "ERROR: Layer 2 .config is still missing after configuration." >&2; \
		exit 1; \
	fi
	@if ! grep -Fq 'BR2_DEFCONFIG="$(DEFCONFIG_DIR)/ovos_runtime_defconfig"' "$(LAYER2_OUTPUT)/.config"; then \
		echo "ERROR: $(LAYER2_OUTPUT)/.config is not configured for ovos_runtime_defconfig." >&2; \
		echo "Run 'make layer2-config' explicitly after reviewing the current configuration." >&2; \
		exit 1; \
	fi
	@mkdir -p "$(LOG_DIR)"
	$(MAKE) $(LAYER2_PARALLEL_FLAGS) -C "$(BUILDROOT)" O="$(LAYER2_OUTPUT)" BR2_EXTERNAL="$(BUILDROOT_EXTERNAL)" 2>&1 | tee "$(LOG_DIR)/buildroot_layer2_output.txt"

runtime-manifests: layer2-build
	@test -x "$(LAYER2_OUTPUT)/host/bin/python3.14" || { echo "ERROR: Layer 2 HOST_DIR Python 3.14.9 not found" >&2; exit 1; }
	OVOS_RUNTIME_OUTPUT="$(LAYER2_OUTPUT)" \
	    "$(LAYER2_OUTPUT)/host/bin/python3.14" \
	    "$(BUILDROOT_EXTERNAL)/scripts/generate-runtime-manifests.py"

layer2: runtime-manifests

################################################################################
# Layer 3 — Portable Services
#
# Usage:
#   make layer3-build PORTABLE=ovos_messagebus
#
# Each portable has its own Buildroot output. Layer 2 build/, per-package/ and
# host/ are exposed through dedicated OverlayFS views; all writable state is
# persisted under the corresponding Layer 3 overlay workspace.

layer3-build:
	@PORTABLE="$(PORTABLE)" \
	 LAYER3_RECONFIGURE="$(LAYER3_RECONFIGURE)" \
	 LAYER2_OUTPUT="$(LAYER2_OUTPUT)" \
	 LAYER2_JOBS="$(LAYER2_JOBS)" \
	 LOG_DIR="$(LOG_DIR)" \
	 OUTPUT_ROOT="$(LAYER1_OUTPUT)" \
	 bash "$(BUILDROOT_EXTERNAL)/scripts/layer3-build.sh"

# Build all Layer 3 dependencies declared by mkosi.images and stage their
# manifest-driven payloads. This target does not rebuild Layer 1 or Layer 2.
layer3:
	LAYER1_OUTPUT="$(LAYER1_OUTPUT)" \
	 LAYER2_OUTPUT="$(LAYER2_OUTPUT)" \
	 LAYER2_JOBS="$(LAYER2_JOBS)" \
	 LAYER3_RECONFIGURE="$(LAYER3_RECONFIGURE)" \
	 LOG_DIR="$(LOG_DIR)" \
	 python3 "$(BUILDDIR)/mkosi.hooks/multi-image.py" build-layer3

################################################################################
# Build one Mkosi subimage directly from its own configuration directory.
#
# Mkosi v27.1 has no --image selector. Invoking Mkosi from the selected
# mkosi.images/<id>/ directory makes that subimage the main image, avoiding
# the repository's Host image configuration and all other subimages.
# Universal settings from the repository-level mkosi.conf are passed explicitly.
# BuildSources exposes only the repository paths required by post-output hooks.
#
# Usage:
#   make mkosi-subimage IMAGE=ovos-messagebus

mkosi-subimage:
	@test -n "$(IMAGE)" || { echo "ERROR: Specify IMAGE=<subimage directory name>." >&2; exit 1; }
	@case "$(IMAGE)" in [A-Za-z0-9]* ) \
		case "$(IMAGE)" in *[!A-Za-z0-9.+_~-]*) echo "ERROR: Invalid Mkosi subimage name: $(IMAGE)" >&2; exit 1 ;; esac ;; \
		*) echo "ERROR: Invalid Mkosi subimage name: $(IMAGE)" >&2; exit 1 ;; \
	esac
	@test -d "$(BUILDDIR)/mkosi.images/$(IMAGE)" || { echo "ERROR: Unknown Mkosi subimage: $(IMAGE)" >&2; exit 1; }
	@test -f "$(BUILDDIR)/mkosi.images/$(IMAGE)/mkosi.conf" || { echo "ERROR: Missing mkosi.conf for $(IMAGE)." >&2; exit 1; }
	@test -x "$(LAYER1_OUTPUT)/host/bin/mkosi" || { echo "ERROR: Layer 1 host mkosi not found; run 'make layer1' first." >&2; exit 1; }
	@echo "=== Building Mkosi subimage: $(IMAGE) ==="
	@mkdir -p "$(LAYER1_OUTPUT)/seed-staging" "$(BUILDDIR)/mkosi.host.extra/usr/lib"
	"$(LAYER1_OUTPUT)/host/bin/mkosi" \
		--force \
		--directory="$(BUILDDIR)/mkosi.images/$(IMAGE)" \
		--output-directory="$(MKOSI_OUTPUT)" \
		--build-sources="$(LAYER1_OUTPUT)/seed-staging:buildroot.output/seed-staging,$(BUILDDIR)/mkosi.host.extra/usr/lib:mkosi.host.extra/usr/lib" \
		--minimum-version=27~devel \
		--distribution=custom \
		--architecture=arm64 \
		--tools-tree=no \
		--extra-search-path="$(LAYER1_OUTPUT)/host/bin,$(LAYER1_OUTPUT)/host/sbin,$(LAYER1_OUTPUT)/host/lib,$(LAYER1_OUTPUT)/host/lib/systemd" \
		--verity-key="$(BUILDDIR)/mkosi.key" \
		--verity-certificate="$(BUILDDIR)/mkosi.crt" \
		build

################################################################################
# Mkosi image build — use already-built Layer 1, Layer 2 and Layer 3 artifacts.
#
# This target deliberately does not invoke Buildroot. Run `make layer3` first,
# or use `make image` for the complete distribution build.
#
# Preparation removes only previously generated seed-staging images and
# generator-owned sysupdate transfer files, then regenerates the portable
# attachment drop-in from the discovered Mkosi subimages.

mkosi-image:
	@test -x "$(LAYER1_OUTPUT)/host/bin/mkosi" || { echo "ERROR: Layer 1 host mkosi not found; run 'make layer1' first." >&2; exit 1; }
	@echo "=== Preparing existing Mkosi subimage inputs ==="
	LAYER1_OUTPUT="$(LAYER1_OUTPUT)" \
	 python3 "$(BUILDDIR)/mkosi.hooks/multi-image.py" prepare-mkosi
	@echo "=== Building Mkosi subimages and Host image ==="
	"$(LAYER1_OUTPUT)/host/bin/mkosi" --force --directory="$(BUILDDIR)" --format=disk build
	@echo "=== Validating discovered Mkosi outputs ==="
	LAYER1_OUTPUT="$(LAYER1_OUTPUT)" \
	 MKOSI_OUTPUT="$(MKOSI_OUTPUT)" \
	 python3 "$(BUILDDIR)/mkosi.hooks/multi-image.py" validate
	@test -s "$(HOST_IMAGE)" || { echo "ERROR: Host distribution image not created: $(HOST_IMAGE)" >&2; exit 1; }

################################################################################
# Full distribution build — build all layers before creating the Mkosi image set.

image: layer1 layer2 layer3 mkosi-image

all: image

distribute: image

distribution-image: image

################################################################################
# Existing QEMU targets — use Layer 1's mkosi and the Host disk profile

vm:
	"$(LAYER1_OUTPUT)/host/bin/mkosi" \
		--directory="$(BUILDDIR)" \
		--format=disk \
		--firmware=uefi-secure-boot \
		--firmware-variables=custom \
		--console=interactive \
		vm

vm-ssh:
	"$(LAYER1_OUTPUT)/host/bin/mkosi" \
		--directory="$(BUILDDIR)" \
		--format=disk \
		--firmware=uefi-secure-boot \
		--firmware-variables=custom \
		--runtime-network=none \
		--console=interactive \
		vm -- \
		-nic user,model=virtio-net-pci,net=10.0.3.0/24,host=10.0.3.2,dhcpstart=10.0.3.15,hostfwd=tcp:172.17.0.2:2222-10.0.3.15:22

################################################################################

help:
	@echo "OpenVoiceOS build targets:"
	@echo "Run Buildroot, Mkosi, clean and image commands through the project container:"
	@echo "  ./scripts/enter.sh make <target> [VARIABLE=VALUE]"
	@echo ""
	@echo "Layer 1 — Host:"
	@echo "  make layer1-config         Configure Layer 1 (rpi4_defconfig)"
	@echo "  make layer1                Build the Layer 1 Host output and stage kernel inputs"
	@echo ""
	@echo "Layer 2 — Runtime:"
	@echo "  make layer2-config         Configure Layer 2 (ovos_runtime_defconfig)"
	@echo "  make layer2-build          Build the Layer 2 Runtime rootfs.tar only"
	@echo "  make runtime-manifests     Generate package, filesystem and ABI manifests"
	@echo "  make layer2                Build Layer 2 and generate its manifests"
	@echo ""
	@echo "Layer 3 — Portables:"
	@echo "  make layer3-build PORTABLE=<id>  Build one portable's Buildroot output (low-level)"
	@echo "  make layer3-build PORTABLE=<id> LAYER3_RECONFIGURE=1"
	@echo "                             Reconfigure its Kconfig only; does not build packages"
	@echo "  make layer3                Build all Layer 3 dependencies declared by mkosi.images"
	@echo "                             and stage their manifest-driven payloads"
	@echo ""
	@echo "Mkosi and distribution images:"
	@echo "  make mkosi-image           Build Mkosi images from existing Layer 1/2/3 artifacts"
	@echo "  make mkosi-subimage IMAGE=<id>  Build one Mkosi subimage from existing artifacts"
	@echo "  make image                 Build Layer 1, Layer 2, declared Layer 3 portables and Mkosi images"
	@echo "  make all                   Alias for 'make image'"
	@echo "  make distribute            Alias for 'make image'"
	@echo "  make distribution-image    Alias for 'make image'"
	@echo "  make vm                    Boot the existing Host image in QEMU"
	@echo "  make vm-ssh                Boot QEMU with SSH port forwarding"
	@echo ""
	@echo "Generic Buildroot access:"
	@echo "  make                       Run Buildroot's default target in Layer 1 O= output"
	@echo "  make <buildroot-target>    Forward a target not defined above to Buildroot"
	@echo "  make buildroot-help        Show Buildroot's complete target list"
	@echo ""
	@echo "Clean targets (clean must be the first goal):"
	@echo "  make clean                 Clean all build and image outputs (default)"
	@echo "  make clean all             Same as 'make clean'; does not run the build target 'all'"
	@echo "  make clean host            Clean Layer 1 Host output and Host disk image"
	@echo "  make clean runtime         Clean all Layer 3 portables, then Layer 2 Runtime"
	@echo "  make clean portable IMAGE=<id>  Clean one Layer 3 portable and its related images"
	@echo "  make clean portable all   Clean all Layer 3 portables and their related images"
	@echo ""
	@echo "Clean behavior:"
	@echo "  Runtime clean calls portable all first, then cleans the Runtime Portable and Layer 2 Buildroot output."
	@echo "  Full clean calls Runtime clean first and Host clean second."
	@echo "  Buildroot .config files, Layer 3 Kconfig snapshots/fingerprints and build logs remain."
	@echo "  Host clean delegates Host image/split-artifact cleanup to Mkosi; Runtime and portable images are not selected."
	@echo "  A portable clean removes only its Mkosi image, staged seed copy and generated transfer."
	@echo "  Other portables, the Runtime Portable, Host disk image and aggregate attachment drop-in remain."
	@echo "  Runtime clean preserves the Host image and removes Runtime/Layer 3 images plus generated seed/transfer artifacts."
	@echo "  Mkosi removes only selected image artifacts; mkosi.output itself is retained."
	@echo "  Buildroot downloads/ccache, Docker /cache, source files, overlays, manifests and patches remain."
	@echo ""
	@echo "Available Buildroot defconfigs: $(TARGETS)"
	@echo "Defconfig helper targets: $(TARGETS_CONFIG)"

endif # CLEAN_GOAL_DISPATCH
