# cosmic-theme-gen

Generates `packaging/demesne-themes/cosmic/`: COSMIC's theme builder *and* the
computed theme for Milky Way Night (Dark) and Dawn (Light). COSMIC draws with
the computed theme, so shipping only builder keys leaves the stock accent.

Build it against the libcosmic revision COSMIC 1.12 uses (cosmic-panel's
Cargo.lock: `be7937d5c2495d002311709d0e68c3f8f845265a`):

    git clone https://github.com/pop-os/libcosmic && cd libcosmic
    git checkout be7937d5c2495d002311709d0e68c3f8f845265a
    git submodule update --init --depth 1 iced
    cp ../demesne-linux/tools/cosmic-theme-gen/demesne.rs cosmic-theme/examples/
    cargo build -p cosmic-theme --example demesne
    XDG_CONFIG_HOME=/tmp/out ./target/debug/examples/demesne
    rm -rf ../demesne-linux/packaging/demesne-themes/cosmic
    cp -a /tmp/out/cosmic ../demesne-linux/packaging/demesne-themes/cosmic

Colours here must match `docs/design.md` and the Milky Way palette.
