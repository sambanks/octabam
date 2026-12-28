#!/usr/bin/env bash
# Debian/Ubuntu (including WSL2): install the system tools with apt, build the
# m68k-elf cross-compiler with scripts/m68k-toolchain.sh, then run
# scripts/setup.sh. Idempotent. M68K_PREFIX overrides the toolchain prefix
# (default $HOME/.local/m68k-elf); add its bin/ to PATH for later shells.
# The gcc build dependencies are installed only when the toolchain is absent;
# OPTIONAL_TOOLS=0 leaves out binwalk and radare2; EXTRA_PACKAGES adds
# packages (CI: ccache).
set -euo pipefail
cd "$(dirname "$0")/.."

command -v apt-get >/dev/null 2>&1 \
  || { echo "setup-linux: apt-get not found; install the packages named in scripts/setup-linux.sh with your package manager, run scripts/m68k-toolchain.sh and scripts/setup.sh" >&2; exit 1; }

SUDO=""
[ "$(id -u)" -eq 0 ] || SUDO="sudo"
PREFIX="${M68K_PREFIX:-$HOME/.local/m68k-elf}"
pkgs=(lsof build-essential cmake git curl unzip xxd binutils python3 python3-numpy)
[ "${OPTIONAL_TOOLS:-1}" = 0 ] || pkgs+=(binwalk radare2)
scripts/m68k-toolchain.sh --check "$PREFIX" \
  || pkgs+=(pkgconf texinfo libgmp-dev libmpfr-dev libmpc-dev libisl-dev libzstd-dev zlib1g-dev)
# shellcheck disable=SC2206
pkgs+=(${EXTRA_PACKAGES:-})
# apt-get update fails as a whole when any one source does: a runner image's packages.microsoft.com answered 403
# (no longer signed) while every Ubuntu index came down, and the gate unit stopped here with exit 100. An index
# that did not come down shows as a missing package at the install below, which still stops the setup.
apt_update() {
  $SUDO apt-get update && return 0
  echo "setup-linux: apt-get update reported a failed source; going on with the indexes it fetched" >&2
}
apt_update

# An image can ship with no Ubuntu archive in apt's sources (GitHub's ubuntu-26.04 runner image 20261207.23.1 has
# only packages.microsoft.com): every Ubuntu package then has no candidate. On Ubuntu, add the release's archive and
# update again.
ubuntu_archive_sources() {   # <codename> <archive> <security>: a deb822 sources file for an Ubuntu release
  local key=/usr/share/keyrings/ubuntu-archive-keyring.gpg signed=""
  [ -f "$key" ] && signed="Signed-By: $key"
  printf 'Types: deb\nURIs: %s\nSuites: %s %s-updates %s-backports\nComponents: main universe restricted multiverse\n%s\n\n' \
    "$2" "$1" "$1" "$1" "$signed"
  printf 'Types: deb\nURIs: %s\nSuites: %s-security\nComponents: main universe restricted multiverse\n%s\n' "$3" "$1" "$signed"
}
# `apt-cache policy` lists each source's release fields; an Ubuntu archive or mirror carries o=Ubuntu (captured
# first: under pipefail, grep -q closing the pipe early would read as a failure)
policy="$(apt-cache policy 2>/dev/null || true)"
if ! grep -q 'o=Ubuntu,' <<<"$policy"; then
  # shellcheck disable=SC1091
  . /etc/os-release
  if [ "${ID:-}" = ubuntu ] && [ -n "${VERSION_CODENAME:-}" ]; then
    case "$(dpkg --print-architecture)" in
      amd64|i386) archive=http://archive.ubuntu.com/ubuntu; security=http://security.ubuntu.com/ubuntu ;;
      *)          archive=http://ports.ubuntu.com/ubuntu-ports; security="$archive" ;;
    esac
    echo "setup-linux: apt has no Ubuntu archive for $VERSION_CODENAME; adding $archive" >&2
    ubuntu_archive_sources "$VERSION_CODENAME" "$archive" "$security" \
      | $SUDO tee /etc/apt/sources.list.d/octabam-ubuntu-archive.sources >/dev/null
    apt_update
  fi
fi
$SUDO apt-get install -y "${pkgs[@]}"
command -v uv >/dev/null 2>&1 \
  || echo "setup-linux: uv not installed; make emu-setup needs it (curl -LsSf https://astral.sh/uv/install.sh | sh)"

scripts/m68k-toolchain.sh "$PREFIX"
export PATH="$PREFIX/bin:$PATH"
echo "setup-linux: add $PREFIX/bin to PATH for later shells"

exec scripts/setup.sh
