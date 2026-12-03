#!/usr/bin/env bash
# Bootstrap a Rust development host on a network that blocks or throttles
# crates.io, static.rust-lang.org and github.com.
#
# What it does:
#   1. points APT at a domestic mirror and installs a C/Rust build toolchain
#   2. installs rustup + stable + nightly from the TUNA mirror
#   3. writes ~/.cargo/config.toml to resolve crates.io through a sparse mirror
#   4. installs cargo-fuzz (for libFuzzer targets)
#
# Requirements: a Debian/Ubuntu host, root (or sudo), outbound HTTPS to the
# mirrors below. Nothing here is machine-specific: no hostnames, addresses or
# credentials are baked in.
#
# Usage:
#   sudo bash scripts/bootstrap-cn-rust.sh
#   sudo APT_MIRROR= bash scripts/bootstrap-cn-rust.sh   # keep stock APT sources
#
# Overridable settings (environment):
#   APT_MIRROR      APT host to substitute for archive.ubuntu.com (default
#                   mirror.nju.edu.cn; set it to an empty string to skip)
#   RUSTUP_MIRROR   rustup distribution mirror (default TUNA)
#   CRATES_MIRROR   cargo registry to use (default USTC sparse index)
set -euo pipefail

APT_MIRROR="${APT_MIRROR-mirror.nju.edu.cn}"
RUSTUP_MIRROR="${RUSTUP_MIRROR-https://mirrors.tuna.tsinghua.edu.cn/rustup}"
CRATES_MIRROR="${CRATES_MIRROR-sparse+https://mirrors.ustc.edu.cn/crates.io-index/}"

log() { printf '\n==> %s\n' "$*"; }
die() { printf 'error: %s\n' "$*" >&2; exit 1; }

[ "$(id -u)" -eq 0 ] || die "run as root (or via sudo)"
command -v curl >/dev/null || die "curl is required"

# 1. APT -------------------------------------------------------------------
if [ -n "$APT_MIRROR" ] && command -v apt-get >/dev/null; then
  log "pointing APT at $APT_MIRROR"
  shopt -s nullglob
  for f in /etc/apt/sources.list /etc/apt/sources.list.d/*.list /etc/apt/sources.list.d/*.sources; do
    [ -f "$f" ] || continue
    sed -i \
      -e "s|//archive.ubuntu.com|//$APT_MIRROR|g" \
      -e "s|//security.ubuntu.com|//$APT_MIRROR|g" \
      -e "s|//ports.ubuntu.com|//$APT_MIRROR|g" "$f"
  done
  shopt -u nullglob
  apt-get update
  DEBIAN_FRONTEND=noninteractive apt-get install -y \
    build-essential pkg-config git ca-certificates xz-utils clang llvm cmake python3 unzip
fi

# 2. rustup -----------------------------------------------------------------
case "$(uname -m)" in
  x86_64) RUST_ARCH=x86_64 ;;
  aarch64 | arm64) RUST_ARCH=aarch64 ;;
  *) die "unsupported architecture: $(uname -m)" ;;
esac

export RUSTUP_DIST_SERVER="$RUSTUP_MIRROR"
export RUSTUP_UPDATE_ROOT="$RUSTUP_MIRROR/rustup"

log "installing rustup for $RUST_ARCH from $RUSTUP_MIRROR"
tmp="$(mktemp)"
trap 'rm -f "$tmp"' EXIT
curl -fsSL -o "$tmp" "$RUSTUP_MIRROR/rustup/dist/$RUST_ARCH-unknown-linux-gnu/rustup-init"
chmod +x "$tmp"
"$tmp" -y --no-modify-path --profile default --default-toolchain stable

CARGO_BIN="${CARGO_HOME:-$HOME/.cargo}/bin"
"$CARGO_BIN/rustup" toolchain install nightly --profile minimal

# 3. crates mirror ----------------------------------------------------------
log "configuring the crates registry mirror"
mkdir -p "${CARGO_HOME:-$HOME/.cargo}"
cargo_config="${CARGO_HOME:-$HOME/.cargo}/config.toml"
if ! grep -qs '\[source.crates-io\]' "$cargo_config"; then
  cat >"$cargo_config" <<EOF
[source.crates-io]
replace-with = "cn"

[source.cn]
registry = "$CRATES_MIRROR"
EOF
else
  log "leaving existing $cargo_config untouched"
fi

# 4. fuzz tooling -----------------------------------------------------------
log "installing cargo-fuzz"
"$CARGO_BIN/cargo" install cargo-fuzz --locked --version 0.13.1

# 5. verify -----------------------------------------------------------------
log "versions"
"$CARGO_BIN/rustc" -V
"$CARGO_BIN/cargo" -V
"$CARGO_BIN/cargo" +nightly fuzz --version

cat <<'EOF'

Done. If your shell does not already load it, add this to ~/.bashrc:
    source "$HOME/.cargo/env"
EOF
