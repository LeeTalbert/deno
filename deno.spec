# git clone https://github.com/denoland/rusty_v8.git rusty_v8
# cd rusty_v8
# git checkout v150.4.0
# git submodule update --init --recursive
# cd ..
# rm -rf rusty_v8/*.git
# tar -cJvf rusty_v8-150.4.0.tar.xz rusty_v8
# git clone https://github.com/denoland/deno.git deno
# cd deno
# git checkout v2.9.8
# cargo vendor
# rm -rf git
# cd ..
# tar -cJvf deno-VERSION-vendor.tar.xz deno

%global rusty_v8_ver 150.4.0

Name:		deno
Version:	2.9.8
Release:	1
Summary:	A secure runtime for JavaScript and TypeScript
License:	MIT
Group:		Development/Other
URL:		https://deno.com
# See git clone/checkout instructions above
Source0:	%{name}-%{version}-vendor.tar.xz
Source1:	rusty_v8-%{rusty_v8_ver}.tar.xz
Patch0:		compiler-rt-adjust-paths.patch
Patch1:		deno-2.9.6-rust-system.patch

BuildRequires:	bindgen
BuildRequires:	cmake
BuildRequires:	git-core
BuildRequires:	gn
BuildRequires:	clang-devel
BuildRequires:	lld
BuildRequires:	nodejs
BuildRequires:	ninja
BuildRequires:	python
BuildRequires:	rust-packaging
BuildRequires:  rustfmt
BuildRequires:	pkgconfig(lcms2)
BuildRequires:	pkgconfig(libffi)
BuildRequires:	pkgconfig(sqlite3)
BuildRequires:	pkgconfig(zlib)
BuildRequires:	pkgconfig(libzstd)
BuildRequires:	pkgconfig(protobuf)
BuildRequires:  pkgconfig(libunwind-llvm)

%description
Deno is a simple, modern and secure runtime for JavaScript and TypeScript
built on the V8 JavaScript engine and the Rust programming language.

%prep
%setup -q -a1 -n %{name}
tar -xf %{S:1}

pushd rusty_v8
%autopatch -p1
mkdir -p third_party/rust-toolchain/bin
ln -s %{_bindir}/rustc third_party/rust-toolchain/bin/rustc
popd

cat >> Cargo.toml <<'EOF'

[patch.crates-io]
v8 = { path = 'rusty_v8' }
EOF

# Keep the V8 backend while disabling Deno's self-upgrade and vendored zlib-ng
sed -i \
  -e '/^v8 = \[/s/"__runtime_defaults", //' \
  -e '/^keyring =/s/, "vendored"//' \
  cli/Cargo.toml

mkdir -p .cargo
cat > .cargo/config.toml <<'EOF'
[source.crates-io]
replace-with = "vendored-sources"

[source.vendored-sources]
directory = "vendor"
EOF

%build
export CFLAGS="${CFLAGS/_FORTIFY_SOURCE=3/_FORTIFY_SOURCE=2}"
export CXXFLAGS="${CXXFLAGS/_FORTIFY_SOURCE=3/_FORTIFY_SOURCE=2}"

_clang_major=$(clang -dumpversion | cut -d. -f1)
_rustc_version=$(rustc --version | awk '{print $2}')

export CC=clang CXX=clang++ AR=%{_bindir}/ar NM=nm
export BUILD_CC=clang BUILD_CXX=clang++ BUILD_AR=%{_bindir}/ar BUILD_NM=nm
export V8_FROM_SOURCE=1
export CLANG_BASE_PATH=/usr
export GN=%{_bindir}/gn
export NINJA=%{_bindir}/ninja

# GN's bindgen action resolves the bindgen/rustfmt binaries from
# $rust_bindgen_root/bin and libclang from $rust_bindgen_root/lib.
# We keep libclang in %{_libdir}, so build a root
# pointing at the system tools.
_bindgen_root=$(mktemp -d)
mkdir -p "$_bindgen_root/bin"
ln -s %{_bindir}/bindgen  "$_bindgen_root/bin/bindgen"
ln -s %{_bindir}/rustfmt  "$_bindgen_root/bin/rustfmt"
ln -s %{_libdir}          "$_bindgen_root/lib"

export EXTRA_GN_ARGS="custom_toolchain=\"//build/toolchain/linux/unbundle:default\" host_toolchain=\"//build/toolchain/linux/unbundle:default\" clang_version=\"${_clang_major}\" rust_sysroot_absolute=\"/usr\" rust_bindgen_root=\"$_bindgen_root\" rustc_version=\"${_rustc_version}\" use_sysroot=false use_chromium_rust_toolchain=false"
export LCMS2_LIB_DIR=%{_libdir}
export LIBSQLITE3_SYS_USE_PKG_CONFIG=1
export ZSTD_SYS_USE_PKG_CONFIG=1
export CARGO_FEATURE_SYSTEM=1
export RUSTC_BOOTSTRAP=1

cargo build --offline --release


%check
./target/release/deno run tests/testdata/run/002_hello.ts

%install
install -Dm755 target/release/deno %{buildroot}%{_bindir}/deno

mkdir -p %{buildroot}%{_datadir}/bash-completion/completions
./target/release/deno completions bash > %{buildroot}%{_datadir}/bash-completion/completions/%{name}
mkdir -p %{buildroot}%{_datadir}/zsh/site-functions
./target/release/deno completions zsh > %{buildroot}%{_datadir}/zsh/site-functions/_deno
mkdir -p %{buildroot}%{_datadir}/fish/vendor_completions.d
./target/release/deno completions fish > %{buildroot}%{_datadir}/fish/vendor_completions.d/%{name}.fish

install -Dm644 LICENSE.md -t %{buildroot}%{_licensedir}/%{name}/

%files
%{_bindir}/deno
%{_datadir}/bash-completion/completions/%{name}
%{_datadir}/zsh/site-functions/_deno
%{_datadir}/fish/vendor_completions.d/%{name}.fish
%license LICENSE.md
