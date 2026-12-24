#!/bin/sh
# Builds tools/n9-cam/n9-cam (static, runs on Alpine too)
cd "$(dirname "$0")/n9-cam" || exit 1
podman run --rm -v "$PWD":/w:Z -w /w localhost/cheip-n9-builder:latest arm-linux-gnueabihf-gcc -static -O3 -ffast-math -march=armv7-a -mtune=cortex-a8 -mfpu=neon -Wall -Wextra -D__user= -o n9-cam n9-cam.c -lm
