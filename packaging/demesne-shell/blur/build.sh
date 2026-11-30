#!/bin/sh
# Build libdemesne-blur.so: wayland-scanner + cc. Needs wayland-devel and wayland-protocols-devel.
set -eu
cd "$(dirname "$0")"
XML="$(pkg-config --variable=pkgdatadir wayland-protocols)/staging/ext-background-effect/ext-background-effect-v1.xml"
wayland-scanner client-header "$XML" ext-background-effect-v1-client-protocol.h
wayland-scanner private-code "$XML" ext-background-effect-v1-protocol.c
${CC:-cc} ${CFLAGS:--O2} -fPIC -shared -o libdemesne-blur.so demesne-blur.c ext-background-effect-v1-protocol.c \
    $(pkg-config --cflags --libs wayland-client) -lm
