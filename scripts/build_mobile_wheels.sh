#!/usr/bin/env bash
set -euo pipefail

# ==============================================================================
# Configuration & Versions
# ==============================================================================
PYTHON_VER="3.15"
PYTHON_TAG="cp315"

OPENSSL_VER="3.5.10"
CRYPTOGRAPHY_VER="51.0.1"
LIBXML2_VER="2.13.5"
LIBXSLT_VER="1.1.42"
LXML_VER="5.3.0"
LIBFFI_VER="3.4.7"
CFFI_VER="2.0.0"

# PRIVATE TEST BUILD ONLY: scikit-build's core-c-hello sample (package skcdpure),
# built unmodified, to show App Store Connect rejecting a scikit-build-core
# extension module (a Mach-O bundle). Pinned to an upstream commit so anyone can
# rebuild the same wheel from source.
SKB_SAMPLES_REV="d58b85c7c63da86007a0441b7afd81106e088a6e"
SKCDPURE_VER="0.1.0"
# Pinned so a later fix commit differs only by the fix. The build uses
# scikit-build-core's defaults: no CMAKE_ARGS or SKBUILD_* overrides.
SKBUILD_CORE_VER="1.2.0"
# Fix under test: link the module as a dylib (scripts/ios_module_dylib.cmake).
# The build tag gives the fixed wheel its own name, so it is built even when the
# untagged (broken) wheel is in the wheelhouse, and pip prefers it.
SKCD_BUILD_TAG="1"
SKCD_DYLIB_FIX="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/ios_module_dylib.cmake"

FORCE_REBUILD="${FORCE_REBUILD:-0}"

WORK_DIR="${WORK_DIR:-$HOME/Documents/mobile-wheel-build}"
SRC_DIR="$WORK_DIR/src"
DEPS_DIR="$WORK_DIR/deps"
BUILD_TMP="$WORK_DIR/build-tmp"
WHEELHOUSE="$WORK_DIR/wheelhouse"
BIN_DIR="$WORK_DIR/bin"

export CARGO_HOME="${CARGO_HOME:-$HOME/.cargo}"
export RUSTUP_HOME="${RUSTUP_HOME:-$HOME/.rustup}"
export PATH="$CARGO_HOME/bin:$PATH"

HOST_PY_BIN="${HOST_PY_BIN:-/Library/Frameworks/Python.framework/Versions/${PYTHON_VER}/bin/python${PYTHON_VER}}"
HOST_CFFI_VENV="$WORK_DIR/host-cffi-venv"
HOST_PY_SHIM="$BIN_DIR/host-python3"

# Android SDK / NDK (NDK r27 LTS default used by cibuildwheel)
export ANDROID_HOME="${ANDROID_HOME:-$HOME/Library/Android/sdk}"
ANDROID_NDK_VER="${ANDROID_NDK_VER:-27.3.13750724}"
ANDROID_API=24

NCPU="$(sysctl -n hw.ncpu)"

mkdir -p "$SRC_DIR" "$DEPS_DIR" "$BUILD_TMP" "$WHEELHOUSE" "$BIN_DIR"

# ==============================================================================
# Wheel Presence & Dependency Planner
# ==============================================================================
has_wheel() {
    local pattern="$1"
    if [[ "$FORCE_REBUILD" == "1" ]]; then
        return 1
    fi
    compgen -G "$WHEELHOUSE/$pattern" >/dev/null 2>&1
}

plan_builds() {
    NEED_CRYPTO_IOS_SIM=0
    NEED_CRYPTO_IOS_DEV=0
    NEED_CRYPTO_AND_ARM64=0
    NEED_CRYPTO_AND_X86_64=0

    NEED_LXML_IOS_SIM=0
    NEED_LXML_IOS_DEV=0
    NEED_LXML_AND_ARM64=0
    NEED_LXML_AND_X86_64=0

    NEED_CFFI_AND_ARM64=0
    NEED_CFFI_AND_X86_64=0

    NEED_SKCD_IOS_SIM=0
    NEED_SKCD_IOS_DEV=0

    has_wheel "cryptography-${CRYPTOGRAPHY_VER}-*ios*arm64_iphonesimulator*.whl" || NEED_CRYPTO_IOS_SIM=1
    has_wheel "cryptography-${CRYPTOGRAPHY_VER}-*ios*arm64_iphoneos*.whl"        || NEED_CRYPTO_IOS_DEV=1
    has_wheel "cryptography-${CRYPTOGRAPHY_VER}-*android*arm64_v8a*.whl"         || NEED_CRYPTO_AND_ARM64=1
    has_wheel "cryptography-${CRYPTOGRAPHY_VER}-*android*x86_64*.whl"          || NEED_CRYPTO_AND_X86_64=1

    has_wheel "lxml-${LXML_VER}-*ios*arm64_iphonesimulator*.whl"                || NEED_LXML_IOS_SIM=1
    has_wheel "lxml-${LXML_VER}-*ios*arm64_iphoneos*.whl"                       || NEED_LXML_IOS_DEV=1
    has_wheel "lxml-${LXML_VER}-*android*arm64_v8a*.whl"                        || NEED_LXML_AND_ARM64=1
    has_wheel "lxml-${LXML_VER}-*android*x86_64*.whl"                         || NEED_LXML_AND_X86_64=1

    has_wheel "cffi-${CFFI_VER}-*android*arm64_v8a*.whl"                        || NEED_CFFI_AND_ARM64=1
    has_wheel "cffi-${CFFI_VER}-*android*x86_64*.whl"                         || NEED_CFFI_AND_X86_64=1

    has_wheel "skcdpure-${SKCDPURE_VER}-${SKCD_BUILD_TAG}-*ios*arm64_iphonesimulator*.whl" || NEED_SKCD_IOS_SIM=1
    has_wheel "skcdpure-${SKCDPURE_VER}-${SKCD_BUILD_TAG}-*ios*arm64_iphoneos*.whl"        || NEED_SKCD_IOS_DEV=1
    NEED_SKCD_ANY=$(( NEED_SKCD_IOS_SIM || NEED_SKCD_IOS_DEV ))

    NEED_CRYPTO_ANY=$(( NEED_CRYPTO_IOS_SIM || NEED_CRYPTO_IOS_DEV || NEED_CRYPTO_AND_ARM64 || NEED_CRYPTO_AND_X86_64 ))
    NEED_LXML_ANY=$(( NEED_LXML_IOS_SIM || NEED_LXML_IOS_DEV || NEED_LXML_AND_ARM64 || NEED_LXML_AND_X86_64 ))
    NEED_CFFI_ANY=$(( NEED_CFFI_AND_ARM64 || NEED_CFFI_AND_X86_64 ))

    NEED_IOS_ANY=$(( NEED_CRYPTO_IOS_SIM || NEED_CRYPTO_IOS_DEV || NEED_LXML_IOS_SIM || NEED_LXML_IOS_DEV || NEED_SKCD_ANY ))
    NEED_ANDROID_ANY=$(( NEED_CRYPTO_AND_ARM64 || NEED_CRYPTO_AND_X86_64 || NEED_LXML_AND_ARM64 || NEED_LXML_AND_X86_64 || NEED_CFFI_AND_ARM64 || NEED_CFFI_AND_X86_64 ))

    # Native C dependencies are only needed if their consuming wheel is needed
    NEED_OSSL_IOS_SIM=$NEED_CRYPTO_IOS_SIM
    NEED_OSSL_IOS_DEV=$NEED_CRYPTO_IOS_DEV
    NEED_OSSL_AND_ARM64=$NEED_CRYPTO_AND_ARM64
    NEED_OSSL_AND_X86_64=$NEED_CRYPTO_AND_X86_64

    NEED_XML_IOS_SIM=$NEED_LXML_IOS_SIM
    NEED_XML_IOS_DEV=$NEED_LXML_IOS_DEV
    NEED_XML_AND_ARM64=$NEED_LXML_AND_ARM64
    NEED_XML_AND_X86_64=$NEED_LXML_AND_X86_64

    NEED_FFI_AND_ARM64=$NEED_CFFI_AND_ARM64
    NEED_FFI_AND_X86_64=$NEED_CFFI_AND_X86_64

    NEED_OSSL_ANY=$(( NEED_OSSL_IOS_SIM || NEED_OSSL_IOS_DEV || NEED_OSSL_AND_ARM64 || NEED_OSSL_AND_X86_64 ))
    NEED_XML_ANY=$(( NEED_XML_IOS_SIM || NEED_XML_IOS_DEV || NEED_XML_AND_ARM64 || NEED_XML_AND_X86_64 ))
    NEED_FFI_ANY=$(( NEED_FFI_AND_ARM64 || NEED_FFI_AND_X86_64 ))

    echo "==> Build plan (WHEELHOUSE=$WHEELHOUSE, FORCE_REBUILD=$FORCE_REBUILD):"
    echo "    cryptography : ios_sim=$NEED_CRYPTO_IOS_SIM ios_dev=$NEED_CRYPTO_IOS_DEV and_arm64=$NEED_CRYPTO_AND_ARM64 and_x86_64=$NEED_CRYPTO_AND_X86_64"
    echo "    lxml         : ios_sim=$NEED_LXML_IOS_SIM ios_dev=$NEED_LXML_IOS_DEV and_arm64=$NEED_LXML_AND_ARM64 and_x86_64=$NEED_LXML_AND_X86_64"
    echo "    cffi         : and_arm64=$NEED_CFFI_AND_ARM64 and_x86_64=$NEED_CFFI_AND_X86_64"
    echo "    skcdpure     : ios_sim=$NEED_SKCD_IOS_SIM ios_dev=$NEED_SKCD_IOS_DEV (scikit-build-sample-projects@${SKB_SAMPLES_REV:0:7}, build tag ${SKCD_BUILD_TAG}, dylib fix)"
    echo "    openssl      : ios_sim=$NEED_OSSL_IOS_SIM ios_dev=$NEED_OSSL_IOS_DEV and_arm64=$NEED_OSSL_AND_ARM64 and_x86_64=$NEED_OSSL_AND_X86_64"
    echo "    xml2/xslt    : ios_sim=$NEED_XML_IOS_SIM ios_dev=$NEED_XML_IOS_DEV and_arm64=$NEED_XML_AND_ARM64 and_x86_64=$NEED_XML_AND_X86_64"
    echo "    libffi       : and_arm64=$NEED_FFI_AND_ARM64 and_x86_64=$NEED_FFI_AND_X86_64"
}

# ==============================================================================
# Helper: Resolve Cached iOS XCframework (e.g. 3.15.2 or 3.15.3)
# ==============================================================================
resolve_ios_xcframework() {
    local found
    found="$(find "$HOME/Library/Caches/cibuildwheel" -maxdepth 3 -path "*${PYTHON_VER}.*iOS-XCframework/Python.xcframework" 2>/dev/null | sort -V | tail -n 1 || true)"
    if [[ -z "$found" ]]; then
        uvx cibuildwheel --platform ios --only "${PYTHON_TAG}-ios_arm64_iphonesimulator" >/dev/null 2>&1 || true
        found="$(find "$HOME/Library/Caches/cibuildwheel" -maxdepth 3 -path "*${PYTHON_VER}.*iOS-XCframework/Python.xcframework" 2>/dev/null | sort -V | tail -n 1 || true)"
    fi
    if [[ -z "$found" ]]; then
        echo "Error: Could not resolve Python ${PYTHON_VER}.* iOS-XCframework in ~/Library/Caches/cibuildwheel" >&2
        exit 1
    fi
    echo "$found"
}

# ==============================================================================
# Helper: iOS Linker Wrappers (invoke ld directly; remap -lclang_rt.osx)
# ==============================================================================
setup_ios_linker_wrappers() {
    cat <<'EOF' > "$BIN_DIR/ios-device-ld.sh"
#!/usr/bin/env bash
set -euo pipefail
LD_BIN="$(xcrun --sdk iphoneos --find ld)"
args=()
for arg in "$@"; do
    if [[ "$arg" == "-lclang_rt.osx" ]]; then
        args+=("-lclang_rt.ios")
    else
        args+=("$arg")
    fi
done
exec "$LD_BIN" "${args[@]}"
EOF
    chmod +x "$BIN_DIR/ios-device-ld.sh"

    cat <<'EOF' > "$BIN_DIR/ios-sim-ld.sh"
#!/usr/bin/env bash
set -euo pipefail
LD_BIN="$(xcrun --sdk iphonesimulator --find ld)"
args=()
for arg in "$@"; do
    if [[ "$arg" == "-lclang_rt.osx" ]]; then
        args+=("-lclang_rt.iossim")
    else
        args+=("$arg")
    fi
done
exec "$LD_BIN" "${args[@]}"
EOF
    chmod +x "$BIN_DIR/ios-sim-ld.sh"
}

# ==============================================================================
# Helper: Android Compiler Wrapper (injects .../python/prefix/include/python3.15)
# ==============================================================================
setup_android_compiler_wrapper() {
    cat <<EOF > "$BIN_DIR/android-clang-wrap.sh"
#!/usr/bin/env bash
set -uo pipefail

REAL_CC="\${REAL_ANDROID_CC:?REAL_ANDROID_CC must be set}"
EXTRA_INCS=()
prev=""

for arg in "\$@"; do
    candidate=""
    case "\$arg" in
        -I*/python/prefix/include)
            candidate="\${arg#-I}/python${PYTHON_VER}"
            ;;
        */python/prefix/include)
            if [[ "\$prev" == "-I" ]]; then
                candidate="\${arg}/python${PYTHON_VER}"
            fi
            ;;
    esac
    if [[ -n "\$candidate" && -d "\$candidate" ]]; then
        EXTRA_INCS+=("-I\${candidate}")
    fi
    prev="\$arg"
done

if [[ \${#EXTRA_INCS[@]} -eq 0 && -n "\${CIBUILDWHEEL_BUILD_IDENTIFIER:-}" ]]; then
    for base in /private/var/folders/*/*/T/cibw-run-*/"\${CIBUILDWHEEL_BUILD_IDENTIFIER}"/python/prefix/include/python${PYTHON_VER}; do
        if [[ -d "\$base" ]]; then
            EXTRA_INCS+=("-I\$base")
            break
        fi
    done
fi

if [[ \${#EXTRA_INCS[@]} -gt 0 ]]; then
    exec "\$REAL_CC" "\${EXTRA_INCS[@]}" "\$@"
else
    exec "\$REAL_CC" "\$@"
fi
EOF
    chmod +x "$BIN_DIR/android-clang-wrap.sh"
}

# ==============================================================================
# Step 1: Host Python + CFFI Shim (only when cryptography is needed)
# ==============================================================================
setup_host_cffi() {
    [[ "$NEED_CRYPTO_ANY" -eq 1 ]] || return 0
    echo "==> Setting up host CFFI environment..."
    if [[ ! -x "$HOST_CFFI_VENV/bin/python" ]]; then
        "$HOST_PY_BIN" -m venv "$HOST_CFFI_VENV"
    fi
    "$HOST_CFFI_VENV/bin/pip" install --upgrade pip setuptools cffi

    cat <<EOF > "$HOST_PY_SHIM"
#!/usr/bin/env bash
unset PYTHONPATH
export PYTHONNOUSERSITE=1
exec "$HOST_CFFI_VENV/bin/python" "\$@"
EOF
    chmod +x "$HOST_PY_SHIM"
    "$HOST_PY_SHIM" -c "import cffi, _cffi_backend; print('Host CFFI OK:', _cffi_backend.__file__)"
}

# ==============================================================================
# Step 2: Download Only Needed Sources
# ==============================================================================
download_sources() {
    cd "$SRC_DIR"

    if [[ "$NEED_SKCD_ANY" -eq 1 && ! -d "scikit-build-sample-projects-${SKB_SAMPLES_REV}" ]]; then
        echo "==> Downloading scikit-build-sample-projects @ ${SKB_SAMPLES_REV}..."
        curl -fL "https://github.com/scikit-build/scikit-build-sample-projects/archive/${SKB_SAMPLES_REV}.tar.gz" -o "scikit-build-sample-projects-${SKB_SAMPLES_REV}.tar.gz"
        tar -xzf "scikit-build-sample-projects-${SKB_SAMPLES_REV}.tar.gz"
    fi

    if [[ "$NEED_OSSL_ANY" -eq 1 && ! -d "openssl-${OPENSSL_VER}" ]]; then
        echo "==> Downloading OpenSSL ${OPENSSL_VER}..."
        curl -fL "https://github.com/openssl/openssl/releases/download/openssl-${OPENSSL_VER}/openssl-${OPENSSL_VER}.tar.gz" -o "openssl-${OPENSSL_VER}.tar.gz"
        tar -xzf "openssl-${OPENSSL_VER}.tar.gz"
    fi

    if [[ "$NEED_CRYPTO_ANY" -eq 1 && ! -d "cryptography-${CRYPTOGRAPHY_VER}" ]]; then
        echo "==> Downloading cryptography ${CRYPTOGRAPHY_VER}..."
        curl -fL "https://github.com/pyca/cryptography/archive/refs/tags/${CRYPTOGRAPHY_VER}.tar.gz" -o "cryptography-${CRYPTOGRAPHY_VER}.tar.gz"
        tar -xzf "cryptography-${CRYPTOGRAPHY_VER}.tar.gz"
    fi

    if [[ "$NEED_XML_ANY" -eq 1 && ! -d "libxml2-${LIBXML2_VER}" ]]; then
        echo "==> Downloading libxml2 ${LIBXML2_VER}..."
        LIBXML2_MINOR="${LIBXML2_VER%.*}"
        curl -fL "https://download.gnome.org/sources/libxml2/${LIBXML2_MINOR}/libxml2-${LIBXML2_VER}.tar.xz" -o "libxml2-${LIBXML2_VER}.tar.xz"
        tar -xJf "libxml2-${LIBXML2_VER}.tar.xz"
    fi

    if [[ "$NEED_XML_ANY" -eq 1 && ! -d "libxslt-${LIBXSLT_VER}" ]]; then
        echo "==> Downloading libxslt ${LIBXSLT_VER}..."
        LIBXSLT_MINOR="${LIBXSLT_VER%.*}"
        curl -fL "https://download.gnome.org/sources/libxslt/${LIBXSLT_MINOR}/libxslt-${LIBXSLT_VER}.tar.xz" -o "libxslt-${LIBXSLT_VER}.tar.xz"
        tar -xJf "libxslt-${LIBXSLT_VER}.tar.xz"
    fi

    if [[ "$NEED_LXML_ANY" -eq 1 && ! -d "lxml-${LXML_VER}" ]]; then
        echo "==> Downloading lxml ${LXML_VER} sdist..."
        "$HOST_PY_BIN" -m pip download --no-binary=:all: --no-deps "lxml==${LXML_VER}" -d "$SRC_DIR"
        tar -xzf "lxml-${LXML_VER}.tar.gz"
    fi

    if [[ "$NEED_FFI_ANY" -eq 1 && ! -d "libffi-${LIBFFI_VER}" ]]; then
        echo "==> Downloading libffi ${LIBFFI_VER}..."
        curl -fL "https://github.com/libffi/libffi/releases/download/v${LIBFFI_VER}/libffi-${LIBFFI_VER}.tar.gz" -o "libffi-${LIBFFI_VER}.tar.gz"
        tar -xzf "libffi-${LIBFFI_VER}.tar.gz"
    fi

    if [[ "$NEED_CFFI_ANY" -eq 1 && ! -d "cffi-${CFFI_VER}" ]]; then
        echo "==> Downloading cffi ${CFFI_VER} sdist..."
        "$HOST_PY_BIN" -m pip download --no-binary=:all: --no-deps "cffi==${CFFI_VER}" -d "$SRC_DIR"
        tar -xzf "cffi-${CFFI_VER}.tar.gz"
    fi
}

# ==============================================================================
# Step 3: Patch Needed Sources
# ==============================================================================
patch_cryptography() {
    [[ "$NEED_CRYPTO_ANY" -eq 1 ]] || return 0
    echo "==> Patching cryptography-${CRYPTOGRAPHY_VER}..."
    local CRYPTO_SRC="$SRC_DIR/cryptography-${CRYPTOGRAPHY_VER}"

    "$HOST_PY_BIN" - "$CRYPTO_SRC" <<'PYEOF'
import pathlib, sys, re

root = pathlib.Path(sys.argv[1])

build_rs = root / "src/rust/cryptography-cffi/build.rs"
text = build_rs.read_text()
if "CFFI_HOST_PYTHON" not in text:
    old = 'let python = env::var("PYO3_PYTHON").unwrap_or_else(|_| "python3".to_string());'
    new = 'let python = env::var("CFFI_HOST_PYTHON").or_else(|_| env::var("PYO3_PYTHON")).unwrap_or_else(|_| "python3".to_string());'
    assert old in text, f"Expected pattern not found in {build_rs}"
    build_rs.write_text(text.replace(old, new, 1))
    print("Patched build.rs for CFFI_HOST_PYTHON")

for cargo_toml in root.rglob("Cargo.toml"):
    ctext = cargo_toml.read_text()
    if "abi3t" in ctext:
        ctext_new = re.sub(r'"abi3t"\s*,\s*', '', ctext)
        ctext_new = re.sub(r',\s*"abi3t"', '', ctext_new)
        cargo_toml.write_text(ctext_new)
        print(f"Removed abi3t from {cargo_toml}")
PYEOF
}

patch_lxml() {
    [[ "$NEED_LXML_ANY" -eq 1 ]] || return 0
    echo "==> Patching lxml-${LXML_VER}..."
    local LXML_SRC="$SRC_DIR/lxml-${LXML_VER}"

    "$HOST_PY_BIN" - "$LXML_SRC" <<'PYEOF'
import pathlib, sys

setupinfo = pathlib.Path(sys.argv[1]) / "setupinfo.py"
text = setupinfo.read_text()
target = "subprocess.Popen(cmd, shell=True,"
replacement = 'subprocess.Popen(cmd, shell=True, executable="/bin/sh",'
if replacement not in text and target in text:
    setupinfo.write_text(text.replace(target, replacement))
    print('Patched setupinfo.py to pass executable="/bin/sh" to subprocess.Popen')
PYEOF
}

# ==============================================================================
# Step 4: Build Only Required Static Dependencies
# ==============================================================================
build_ios_openssl_target() {
    local TARGET_KEY="$1"   # ios-sim-arm64 | ios-dev-arm64
    local SDK_NAME="$2"     # iphonesimulator | iphoneos
    local ARCH="$3"         # arm64
    local MIN_VER_FLAG="$4" # -mios-simulator-version-min=13.0 | -miphoneos-version-min=13.0
    local OSSL_TARGET="$5"  # iossimulator-xcrun | ios64-xcrun

    local SDKROOT
    SDKROOT="$(xcrun --sdk "$SDK_NAME" --show-sdk-path)"
    local CC_BIN
    CC_BIN="$(xcrun --sdk "$SDK_NAME" --find cc)"
    local COMMON_CFLAGS="-arch ${ARCH} -isysroot ${SDKROOT} ${MIN_VER_FLAG}"

    local OSSL_PREFIX="$DEPS_DIR/openssl-${OPENSSL_VER}-${TARGET_KEY}"
    local OSSL_BLD="$BUILD_TMP/openssl-${TARGET_KEY}"
    if [[ "$FORCE_REBUILD" == "1" || ! -f "$OSSL_PREFIX/lib/libcrypto.a" ]]; then
        echo "==> Building OpenSSL ${OPENSSL_VER} for ${TARGET_KEY}..."
        rm -rf "$OSSL_BLD" && mkdir -p "$OSSL_BLD"
        cd "$OSSL_BLD"
        SDKROOT="$SDKROOT" CC="$CC_BIN" CFLAGS="$COMMON_CFLAGS" \
            "$SRC_DIR/openssl-${OPENSSL_VER}/Configure" "$OSSL_TARGET" no-shared no-tests \
            --prefix="$OSSL_PREFIX"
        make -j"$NCPU" build_sw
        make install_sw
    else
        echo "==> Skipping OpenSSL ${OPENSSL_VER} for ${TARGET_KEY} (already built)"
    fi
}

build_ios_xml_target() {
    local TARGET_KEY="$1"   # ios-sim-arm64 | ios-dev-arm64
    local SDK_NAME="$2"     # iphonesimulator | iphoneos
    local ARCH="$3"         # arm64
    local MIN_VER_FLAG="$4" # -mios-simulator-version-min=13.0 | -miphoneos-version-min=13.0
    local HOST_TRIPLE="$5"  # aarch64-apple-darwin

    local SDKROOT
    SDKROOT="$(xcrun --sdk "$SDK_NAME" --show-sdk-path)"
    local CC_BIN
    CC_BIN="$(xcrun --sdk "$SDK_NAME" --find cc)"
    local COMMON_CFLAGS="-arch ${ARCH} -isysroot ${SDKROOT} ${MIN_VER_FLAG}"

    local XML_PREFIX="$DEPS_DIR/xml-${TARGET_KEY}"
    local XML2_BLD="$BUILD_TMP/libxml2-${TARGET_KEY}"
    if [[ "$FORCE_REBUILD" == "1" || ! -f "$XML_PREFIX/lib/libxml2.a" ]]; then
        echo "==> Building libxml2 ${LIBXML2_VER} for ${TARGET_KEY}..."
        rm -rf "$XML2_BLD" && mkdir -p "$XML2_BLD"
        cd "$XML2_BLD"
        CC="$CC_BIN" CFLAGS="$COMMON_CFLAGS" LDFLAGS="$COMMON_CFLAGS" \
            "$SRC_DIR/libxml2-${LIBXML2_VER}/configure" \
            --host="$HOST_TRIPLE" \
            --prefix="$XML_PREFIX" \
            --enable-static --disable-shared \
            --without-python --without-lzma --without-http --without-ftp \
            --with-zlib="$SDKROOT/usr" \
            --with-iconv="$SDKROOT/usr"
        make -j"$NCPU"
        make install
    else
        echo "==> Skipping libxml2 ${LIBXML2_VER} for ${TARGET_KEY} (already built)"
    fi

    local XSLT_BLD="$BUILD_TMP/libxslt-${TARGET_KEY}"
    if [[ "$FORCE_REBUILD" == "1" || ! -f "$XML_PREFIX/lib/libxslt.a" ]]; then
        echo "==> Building libxslt ${LIBXSLT_VER} for ${TARGET_KEY}..."
        rm -rf "$XSLT_BLD" && mkdir -p "$XSLT_BLD"
        cd "$XSLT_BLD"
        CC="$CC_BIN" CFLAGS="$COMMON_CFLAGS" LDFLAGS="$COMMON_CFLAGS" \
            "$SRC_DIR/libxslt-${LIBXSLT_VER}/configure" \
            --host="$HOST_TRIPLE" \
            --prefix="$XML_PREFIX" \
            --enable-static --disable-shared \
            --without-python --without-crypto \
            --with-libxml-prefix="$XML_PREFIX"
        make -j"$NCPU"
        make install
    else
        echo "==> Skipping libxslt ${LIBXSLT_VER} for ${TARGET_KEY} (already built)"
    fi
}

build_android_openssl_target() {
    local TARGET_KEY="$1"   # android-arm64 | android-x86_64
    local OSSL_TARGET="$2"  # android-arm64 | android-x86_64
    local NDK_TRIPLE="$3"   # aarch64-linux-android | x86_64-linux-android

    local NDK_DIR="$ANDROID_HOME/ndk/$ANDROID_NDK_VER"
    local HOST_TAG
    HOST_TAG="$(ls "$NDK_DIR/toolchains/llvm/prebuilt" | head -n 1)"
    local TOOLCHAIN_BIN="$NDK_DIR/toolchains/llvm/prebuilt/$HOST_TAG/bin"

    local OSSL_PREFIX="$DEPS_DIR/openssl-${OPENSSL_VER}-${TARGET_KEY}"
    local OSSL_BLD="$BUILD_TMP/openssl-${TARGET_KEY}"
    if [[ "$FORCE_REBUILD" == "1" || ! -f "$OSSL_PREFIX/lib/libcrypto.a" ]]; then
        echo "==> Building OpenSSL ${OPENSSL_VER} for ${TARGET_KEY}..."
        rm -rf "$OSSL_BLD" && mkdir -p "$OSSL_BLD"
        cd "$OSSL_BLD"
        PATH="$TOOLCHAIN_BIN:$PATH" ANDROID_NDK_ROOT="$NDK_DIR" \
            "$SRC_DIR/openssl-${OPENSSL_VER}/Configure" "$OSSL_TARGET" no-shared no-tests \
            -D__ANDROID_API__="$ANDROID_API" \
            --prefix="$OSSL_PREFIX"
        PATH="$TOOLCHAIN_BIN:$PATH" ANDROID_NDK_ROOT="$NDK_DIR" make -j"$NCPU" build_sw
        PATH="$TOOLCHAIN_BIN:$PATH" ANDROID_NDK_ROOT="$NDK_DIR" make install_sw
    else
        echo "==> Skipping OpenSSL ${OPENSSL_VER} for ${TARGET_KEY} (already built)"
    fi
}

build_android_xml_target() {
    local TARGET_KEY="$1"   # android-arm64 | android-x86_64
    local NDK_TRIPLE="$2"   # aarch64-linux-android | x86_64-linux-android

    local NDK_DIR="$ANDROID_HOME/ndk/$ANDROID_NDK_VER"
    local HOST_TAG
    HOST_TAG="$(ls "$NDK_DIR/toolchains/llvm/prebuilt" | head -n 1)"
    local TOOLCHAIN_BIN="$NDK_DIR/toolchains/llvm/prebuilt/$HOST_TAG/bin"
    local CC_BIN="$TOOLCHAIN_BIN/${NDK_TRIPLE}${ANDROID_API}-clang"
    local AR_BIN="$TOOLCHAIN_BIN/llvm-ar"
    local RANLIB_BIN="$TOOLCHAIN_BIN/llvm-ranlib"

    local XML_PREFIX="$DEPS_DIR/xml-${TARGET_KEY}"
    local XML2_BLD="$BUILD_TMP/libxml2-${TARGET_KEY}"
    if [[ "$FORCE_REBUILD" == "1" || ! -f "$XML_PREFIX/lib/libxml2.a" ]]; then
        echo "==> Building libxml2 ${LIBXML2_VER} for ${TARGET_KEY}..."
        rm -rf "$XML2_BLD" && mkdir -p "$XML2_BLD"
        cd "$XML2_BLD"
        CC="$CC_BIN" AR="$AR_BIN" RANLIB="$RANLIB_BIN" \
            CFLAGS="-fPIC" LDFLAGS="-Wl,-z,max-page-size=16384" \
            "$SRC_DIR/libxml2-${LIBXML2_VER}/configure" \
            --host="$NDK_TRIPLE" \
            --prefix="$XML_PREFIX" \
            --enable-static --disable-shared \
            --without-python --without-lzma --without-http --without-ftp --without-iconv
        make -j"$NCPU"
        make install
    else
        echo "==> Skipping libxml2 ${LIBXML2_VER} for ${TARGET_KEY} (already built)"
    fi

    local XSLT_BLD="$BUILD_TMP/libxslt-${TARGET_KEY}"
    if [[ "$FORCE_REBUILD" == "1" || ! -f "$XML_PREFIX/lib/libxslt.a" ]]; then
        echo "==> Building libxslt ${LIBXSLT_VER} for ${TARGET_KEY}..."
        rm -rf "$XSLT_BLD" && mkdir -p "$XSLT_BLD"
        cd "$XSLT_BLD"
        CC="$CC_BIN" AR="$AR_BIN" RANLIB="$RANLIB_BIN" \
            CFLAGS="-fPIC" LDFLAGS="-Wl,-z,max-page-size=16384" \
            "$SRC_DIR/libxslt-${LIBXSLT_VER}/configure" \
            --host="$NDK_TRIPLE" \
            --prefix="$XML_PREFIX" \
            --enable-static --disable-shared \
            --without-python --without-crypto \
            --with-libxml-prefix="$XML_PREFIX"
        make -j"$NCPU"
        make install
    else
        echo "==> Skipping libxslt ${LIBXSLT_VER} for ${TARGET_KEY} (already built)"
    fi
}

build_android_libffi_target() {
    local TARGET_KEY="$1"   # android-arm64 | android-x86_64
    local NDK_TRIPLE="$2"   # aarch64-linux-android | x86_64-linux-android

    local NDK_DIR="$ANDROID_HOME/ndk/$ANDROID_NDK_VER"
    local HOST_TAG
    HOST_TAG="$(ls "$NDK_DIR/toolchains/llvm/prebuilt" | head -n 1)"
    local TOOLCHAIN_BIN="$NDK_DIR/toolchains/llvm/prebuilt/$HOST_TAG/bin"
    local CC_BIN="$TOOLCHAIN_BIN/${NDK_TRIPLE}${ANDROID_API}-clang"
    local AR_BIN="$TOOLCHAIN_BIN/llvm-ar"
    local RANLIB_BIN="$TOOLCHAIN_BIN/llvm-ranlib"

    local FFI_PREFIX="$DEPS_DIR/libffi-${LIBFFI_VER}-${TARGET_KEY}"
    local FFI_BLD="$BUILD_TMP/libffi-${TARGET_KEY}"
    if [[ "$FORCE_REBUILD" == "1" || ! -f "$FFI_PREFIX/lib/libffi.a" ]]; then
        echo "==> Building libffi ${LIBFFI_VER} for ${TARGET_KEY}..."
        rm -rf "$FFI_BLD" && mkdir -p "$FFI_BLD"
        cd "$FFI_BLD"
        CC="$CC_BIN" AR="$AR_BIN" RANLIB="$RANLIB_BIN" \
            CFLAGS="-fPIC" LDFLAGS="-Wl,-z,max-page-size=16384" \
            "$SRC_DIR/libffi-${LIBFFI_VER}/configure" \
            --host="$NDK_TRIPLE" \
            --prefix="$FFI_PREFIX" \
            --enable-static --disable-shared --disable-docs
        make -j"$NCPU"
        make install
    else
        echo "==> Skipping libffi ${LIBFFI_VER} for ${TARGET_KEY} (already built)"
    fi
}

build_needed_c_deps() {
    [[ "$NEED_OSSL_IOS_SIM" -eq 1 ]] && build_ios_openssl_target "ios-sim-arm64" "iphonesimulator" "arm64" "-mios-simulator-version-min=13.0" "iossimulator-xcrun"
    [[ "$NEED_OSSL_IOS_DEV" -eq 1 ]] && build_ios_openssl_target "ios-dev-arm64" "iphoneos"        "arm64" "-miphoneos-version-min=13.0"       "ios64-xcrun"

    [[ "$NEED_XML_IOS_SIM" -eq 1 ]] && build_ios_xml_target "ios-sim-arm64" "iphonesimulator" "arm64" "-mios-simulator-version-min=13.0" "aarch64-apple-darwin"
    [[ "$NEED_XML_IOS_DEV" -eq 1 ]] && build_ios_xml_target "ios-dev-arm64" "iphoneos"        "arm64" "-miphoneos-version-min=13.0"       "aarch64-apple-darwin"

    if [[ "$NEED_OSSL_AND_ARM64" -eq 1 || "$NEED_OSSL_AND_X86_64" -eq 1 || "$NEED_XML_AND_ARM64" -eq 1 || "$NEED_XML_AND_X86_64" -eq 1 || "$NEED_FFI_AND_ARM64" -eq 1 || "$NEED_FFI_AND_X86_64" -eq 1 ]]; then
        if [[ ! -d "$ANDROID_HOME/ndk/$ANDROID_NDK_VER" ]]; then
            echo "==> Installing Android NDK $ANDROID_NDK_VER via sdkmanager..."
            yes | "$ANDROID_HOME/cmdline-tools/latest/bin/sdkmanager" "ndk;${ANDROID_NDK_VER}" || true
        fi
    fi

    [[ "$NEED_OSSL_AND_ARM64" -eq 1 ]] && build_android_openssl_target "android-arm64"  "android-arm64"  "aarch64-linux-android"
    [[ "$NEED_OSSL_AND_X86_64" -eq 1 ]] && build_android_openssl_target "android-x86_64" "android-x86_64" "x86_64-linux-android"

    [[ "$NEED_XML_AND_ARM64" -eq 1 ]] && build_android_xml_target "android-arm64"  "aarch64-linux-android"
    [[ "$NEED_XML_AND_X86_64" -eq 1 ]] && build_android_xml_target "android-x86_64" "x86_64-linux-android"

    [[ "$NEED_FFI_AND_ARM64" -eq 1 ]] && build_android_libffi_target "android-arm64"  "aarch64-linux-android"
    [[ "$NEED_FFI_AND_X86_64" -eq 1 ]] && build_android_libffi_target "android-x86_64" "x86_64-linux-android"
    # The last test above is false when libffi isn't needed; under set -e that
    # status would end the script before any wheel is built
    return 0
}

# ==============================================================================
# Step 5: Build Only Missing Wheels with cibuildwheel
# ==============================================================================
build_ios_wheels() {
    [[ "$NEED_IOS_ANY" -eq 1 ]] || { echo "==> Skipping iOS wheels (all present in $WHEELHOUSE)"; return 0; }
    echo "==> Building missing iOS wheels into $WHEELHOUSE..."

    rustup target add aarch64-apple-ios-sim aarch64-apple-ios

    local CIBW_IOS_XCFRAMEWORK
    CIBW_IOS_XCFRAMEWORK="$(resolve_ios_xcframework)"
    echo "==> Using iOS XCframework: $CIBW_IOS_XCFRAMEWORK"

    local PY_SIM_ARM64="$CIBW_IOS_XCFRAMEWORK/ios-arm64_x86_64-simulator/lib-arm64"
    local PY_DEV_ARM64
    PY_DEV_ARM64="$(dirname "$(find "$CIBW_IOS_XCFRAMEWORK/ios-arm64" -name "libpython${PYTHON_VER}.dylib" | head -n 1)")"

    local OSSL_SIM_ARM64="$DEPS_DIR/openssl-${OPENSSL_VER}-ios-sim-arm64"
    local OSSL_DEV_ARM64="$DEPS_DIR/openssl-${OPENSSL_VER}-ios-dev-arm64"

    # 5a. cryptography (iOS)
    local IOS_CRYPTO_BUILDS=()
    [[ "$NEED_CRYPTO_IOS_SIM" -eq 1 ]] && IOS_CRYPTO_BUILDS+=("${PYTHON_TAG}-ios_arm64_iphonesimulator")
    [[ "$NEED_CRYPTO_IOS_DEV" -eq 1 ]] && IOS_CRYPTO_BUILDS+=("${PYTHON_TAG}-ios_arm64_iphoneos")

    if [[ "${#IOS_CRYPTO_BUILDS[@]}" -gt 0 ]]; then
        cd "$SRC_DIR/cryptography-${CRYPTOGRAPHY_VER}"
        rm -rf target
        env MACOSX_DEPLOYMENT_TARGET=11 \
            CIBW_OUTPUT_DIR="$WHEELHOUSE" \
            CIBW_ARCHS_IOS="arm64_iphonesimulator arm64_iphoneos" \
            CIBW_BUILD="${IOS_CRYPTO_BUILDS[*]}" \
            CIBW_XBUILD_TOOLS="rustc cargo" \
            CIBW_ENVIRONMENT="OPENSSL_STATIC=1 OPENSSL_NO_PKG_CONFIG=1 CFFI_HOST_PYTHON=${HOST_PY_SHIM} \
CARGO_TARGET_AARCH64_APPLE_IOS_SIM_LINKER=${BIN_DIR}/ios-sim-ld.sh \
CARGO_TARGET_AARCH64_APPLE_IOS_LINKER=${BIN_DIR}/ios-device-ld.sh \
AARCH64_APPLE_IOS_SIM_OPENSSL_DIR=${OSSL_SIM_ARM64} AARCH64_APPLE_IOS_SIM_OPENSSL_LIB_DIR=${OSSL_SIM_ARM64}/lib AARCH64_APPLE_IOS_SIM_OPENSSL_INCLUDE_DIR=${OSSL_SIM_ARM64}/include \
AARCH64_APPLE_IOS_OPENSSL_DIR=${OSSL_DEV_ARM64} AARCH64_APPLE_IOS_OPENSSL_LIB_DIR=${OSSL_DEV_ARM64}/lib AARCH64_APPLE_IOS_OPENSSL_INCLUDE_DIR=${OSSL_DEV_ARM64}/include \
CARGO_TARGET_AARCH64_APPLE_IOS_SIM_RUSTFLAGS=\"-L native=${PY_SIM_ARM64}\" \
CARGO_TARGET_AARCH64_APPLE_IOS_RUSTFLAGS=\"-L native=${PY_DEV_ARM64}\"" \
            uvx cibuildwheel --platform ios
    fi

    # 5b. lxml (iOS - built per target to isolate WITH_XML2_CONFIG / WITH_XSLT_CONFIG)
    cd "$SRC_DIR/lxml-${LXML_VER}"
    for ENTRY in \
        "${NEED_LXML_IOS_SIM}:${PYTHON_TAG}-ios_arm64_iphonesimulator:ios-sim-arm64" \
        "${NEED_LXML_IOS_DEV}:${PYTHON_TAG}-ios_arm64_iphoneos:ios-dev-arm64"; do
        local NEEDED="${ENTRY%%:*}"
        local REST="${ENTRY#*:}"
        local BUILD_ID="${REST%%:*}"
        local DEP_KEY="${REST##*:}"
        local XML_PREFIX="$DEPS_DIR/xml-${DEP_KEY}"

        [[ "$NEEDED" -eq 1 ]] || continue

        rm -rf build
        env MACOSX_DEPLOYMENT_TARGET=11 \
            CIBW_OUTPUT_DIR="$WHEELHOUSE" \
            CIBW_ARCHS_IOS="arm64_iphonesimulator arm64_iphoneos" \
            CIBW_BUILD="$BUILD_ID" \
            CIBW_ENVIRONMENT="WITH_XML2_CONFIG=${XML_PREFIX}/bin/xml2-config WITH_XSLT_CONFIG=${XML_PREFIX}/bin/xslt-config CFLAGS=\"-I${XML_PREFIX}/include/libxml2 -I${XML_PREFIX}/include\" LDFLAGS=\"-L${XML_PREFIX}/lib -lxml2 -lxslt -lexslt -lz -liconv\"" \
            uvx cibuildwheel --platform ios
    done

    # 5c. skcdpure (iOS) - PRIVATE TEST BUILD: upstream core-c-hello, unmodified
    local IOS_SKCD_BUILDS=()
    [[ "$NEED_SKCD_IOS_SIM" -eq 1 ]] && IOS_SKCD_BUILDS+=("${PYTHON_TAG}-ios_arm64_iphonesimulator")
    [[ "$NEED_SKCD_IOS_DEV" -eq 1 ]] && IOS_SKCD_BUILDS+=("${PYTHON_TAG}-ios_arm64_iphoneos")

    if [[ "${#IOS_SKCD_BUILDS[@]}" -gt 0 ]]; then
        cd "$SRC_DIR/scikit-build-sample-projects-${SKB_SAMPLES_REV}/projects/core-c-hello"
        local SKCD_CONSTRAINTS="$BUILD_TMP/skcdpure-constraints.txt"
        echo "scikit-build-core==${SKBUILD_CORE_VER}" > "$SKCD_CONSTRAINTS"
        echo "==> skcdpure: scikit-build-core ${SKBUILD_CORE_VER}, $(cmake --version | head -n 1), $(ninja --version | sed 's/^/ninja /')"
        # env -u: scikit-build-core's defaults only, whatever the caller's shell has
        env -u CMAKE_ARGS -u SKBUILD_CMAKE_ARGS -u SKBUILD_CMAKE_DEFINE \
            CIBW_OUTPUT_DIR="$WHEELHOUSE" \
            CIBW_ARCHS_IOS="arm64_iphonesimulator arm64_iphoneos" \
            CIBW_BUILD="${IOS_SKCD_BUILDS[*]}" \
            CIBW_XBUILD_TOOLS="cmake ninja" \
            CIBW_TEST_SKIP="*" \
            CIBW_BUILD_VERBOSITY=1 \
            CIBW_ENVIRONMENT="PIP_CONSTRAINT=${SKCD_CONSTRAINTS} SKBUILD_WHEEL_BUILD_TAG=${SKCD_BUILD_TAG} CMAKE_ARGS=-DCMAKE_PROJECT_INCLUDE=${SKCD_DYLIB_FIX}" \
            uvx cibuildwheel --platform ios
        # Show what kind of Mach-O the extension is (expect "dynamically linked
        # shared library" with the fix; "bundle" is the flaw)
        local whl
        for whl in "$WHEELHOUSE"/skcdpure-"${SKCDPURE_VER}"-"${SKCD_BUILD_TAG}"-*ios*.whl; do
            local tmp
            tmp="$(mktemp -d)"
            unzip -q "$whl" -d "$tmp"
            echo "==> $(basename "$whl"): $(file -b "$tmp"/*.so)"
            rm -rf "$tmp"
        done
    fi
}

build_android_wheels() {
    [[ "$NEED_ANDROID_ANY" -eq 1 ]] || { echo "==> Skipping Android wheels (all present in $WHEELHOUSE)"; return 0; }
    echo "==> Building missing Android wheels into $WHEELHOUSE..."

    rustup target add aarch64-linux-android x86_64-linux-android

    local NDK_DIR="$ANDROID_HOME/ndk/$ANDROID_NDK_VER"
    local HOST_TAG
    HOST_TAG="$(ls "$NDK_DIR/toolchains/llvm/prebuilt" | head -n 1)"
    local TOOLCHAIN_BIN="$NDK_DIR/toolchains/llvm/prebuilt/$HOST_TAG/bin"
    local CC_ARM64="$TOOLCHAIN_BIN/aarch64-linux-android${ANDROID_API}-clang"
    local CC_X86_64="$TOOLCHAIN_BIN/x86_64-linux-android${ANDROID_API}-clang"

    local OSSL_AND_ARM64="$DEPS_DIR/openssl-${OPENSSL_VER}-android-arm64"
    local OSSL_AND_X86_64="$DEPS_DIR/openssl-${OPENSSL_VER}-android-x86_64"

    # 5c. cryptography (Android)
    cd "$SRC_DIR/cryptography-${CRYPTOGRAPHY_VER}"
    for A_ENTRY in \
        "${NEED_CRYPTO_AND_ARM64}:${PYTHON_TAG}-android_arm64_v8a:${CC_ARM64}:aarch64_linux_android" \
        "${NEED_CRYPTO_AND_X86_64}:${PYTHON_TAG}-android_x86_64:${CC_X86_64}:x86_64_linux_android"; do
        local A_NEEDED="${A_ENTRY%%:*}"
        local REST="${A_ENTRY#*:}"
        local A_BUILD_ID="${REST%%:*}"
        local REST2="${REST#*:}"
        local A_REAL_CC="${REST2%%:*}"
        local A_RUST_ENV_PREFIX="${REST2##*:}"

        [[ "$A_NEEDED" -eq 1 ]] || continue

        rm -rf target
        env MACOSX_DEPLOYMENT_TARGET=11 \
            ANDROID_HOME="$ANDROID_HOME" \
            CIBW_OUTPUT_DIR="$WHEELHOUSE" \
            CIBW_ARCHS_ANDROID="arm64_v8a x86_64" \
            CIBW_BUILD="$A_BUILD_ID" \
            CIBW_AUDIT_COMMAND_ANDROID="" \
            CIBW_XBUILD_TOOLS="rustc cargo" \
            CIBW_ENVIRONMENT="OPENSSL_STATIC=1 OPENSSL_NO_PKG_CONFIG=1 CFFI_HOST_PYTHON=${HOST_PY_SHIM} \
REAL_ANDROID_CC=${A_REAL_CC} \
CC=${BIN_DIR}/android-clang-wrap.sh \
CC_${A_RUST_ENV_PREFIX}=${BIN_DIR}/android-clang-wrap.sh \
AARCH64_LINUX_ANDROID_OPENSSL_DIR=${OSSL_AND_ARM64} AARCH64_LINUX_ANDROID_OPENSSL_LIB_DIR=${OSSL_AND_ARM64}/lib AARCH64_LINUX_ANDROID_OPENSSL_INCLUDE_DIR=${OSSL_AND_ARM64}/include \
X86_64_LINUX_ANDROID_OPENSSL_DIR=${OSSL_AND_X86_64} X86_64_LINUX_ANDROID_OPENSSL_LIB_DIR=${OSSL_AND_X86_64}/lib X86_64_LINUX_ANDROID_OPENSSL_INCLUDE_DIR=${OSSL_AND_X86_64}/include \
CARGO_TARGET_AARCH64_LINUX_ANDROID_RUSTFLAGS=\"-C link-arg=-Wl,-z,max-page-size=16384\" \
CARGO_TARGET_X86_64_LINUX_ANDROID_RUSTFLAGS=\"-C link-arg=-Wl,-z,max-page-size=16384\"" \
            uvx cibuildwheel --platform android
    done

    # 5d. lxml (Android)
    cd "$SRC_DIR/lxml-${LXML_VER}"
    for ENTRY in \
        "${NEED_LXML_AND_ARM64}:${PYTHON_TAG}-android_arm64_v8a:android-arm64:${CC_ARM64}" \
        "${NEED_LXML_AND_X86_64}:${PYTHON_TAG}-android_x86_64:android-x86_64:${CC_X86_64}"; do
        local L_NEEDED="${ENTRY%%:*}"
        local REST="${ENTRY#*:}"
        local BUILD_ID="${REST%%:*}"
        local REST2="${REST#*:}"
        local DEP_KEY="${REST2%%:*}"
        local L_REAL_CC="${REST2##*:}"
        local XML_PREFIX="$DEPS_DIR/xml-${DEP_KEY}"

        [[ "$L_NEEDED" -eq 1 ]] || continue

        rm -rf build
        env MACOSX_DEPLOYMENT_TARGET=11 \
            ANDROID_HOME="$ANDROID_HOME" \
            CIBW_OUTPUT_DIR="$WHEELHOUSE" \
            CIBW_ARCHS_ANDROID="arm64_v8a x86_64" \
            CIBW_BUILD="$BUILD_ID" \
            CIBW_AUDIT_COMMAND_ANDROID="" \
            CIBW_ENVIRONMENT="REAL_ANDROID_CC=${L_REAL_CC} CC=${BIN_DIR}/android-clang-wrap.sh \
WITH_XML2_CONFIG=${XML_PREFIX}/bin/xml2-config WITH_XSLT_CONFIG=${XML_PREFIX}/bin/xslt-config CFLAGS=\"-I${XML_PREFIX}/include/libxml2 -I${XML_PREFIX}/include\" LDFLAGS=\"-L${XML_PREFIX}/lib -lxml2 -lxslt -lexslt -lz -lm -Wl,-z,max-page-size=16384\"" \
            uvx cibuildwheel --platform android
    done

    # 5e. cffi (Android)
    cd "$SRC_DIR/cffi-${CFFI_VER}"
    for ENTRY in \
        "${NEED_CFFI_AND_ARM64}:${PYTHON_TAG}-android_arm64_v8a:android-arm64:${CC_ARM64}" \
        "${NEED_CFFI_AND_X86_64}:${PYTHON_TAG}-android_x86_64:android-x86_64:${CC_X86_64}"; do
        local C_NEEDED="${ENTRY%%:*}"
        local REST="${ENTRY#*:}"
        local BUILD_ID="${REST%%:*}"
        local REST2="${REST#*:}"
        local DEP_KEY="${REST2%%:*}"
        local C_REAL_CC="${REST2##*:}"
        local FFI_PREFIX="$DEPS_DIR/libffi-${LIBFFI_VER}-${DEP_KEY}"

        [[ "$C_NEEDED" -eq 1 ]] || continue

        rm -rf build
        env MACOSX_DEPLOYMENT_TARGET=11 \
            ANDROID_HOME="$ANDROID_HOME" \
            CIBW_OUTPUT_DIR="$WHEELHOUSE" \
            CIBW_ARCHS_ANDROID="arm64_v8a x86_64" \
            CIBW_BUILD="$BUILD_ID" \
            CIBW_AUDIT_COMMAND_ANDROID="" \
            CIBW_ENVIRONMENT="REAL_ANDROID_CC=${C_REAL_CC} CC=${BIN_DIR}/android-clang-wrap.sh \
PKG_CONFIG_PATH=${FFI_PREFIX}/lib/pkgconfig \
PKG_CONFIG_LIBDIR=${FFI_PREFIX}/lib/pkgconfig:${FFI_PREFIX}/lib \
CFLAGS=\"-I${FFI_PREFIX}/include\" \
LDFLAGS=\"-L${FFI_PREFIX}/lib -lffi -Wl,-z,max-page-size=16384\"" \
            uvx cibuildwheel --platform android
    done
}

# ==============================================================================
# Main Execution
# ==============================================================================
plan_builds
setup_ios_linker_wrappers
setup_android_compiler_wrapper
setup_host_cffi
download_sources
patch_cryptography
patch_lxml
build_needed_c_deps
build_ios_wheels
build_android_wheels

echo "==> Done! Wheels in $WHEELHOUSE:"
ls -lh "$WHEELHOUSE"