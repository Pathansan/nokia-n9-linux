#!/bin/sh
# Builds tools/n9-cam/n9-cam (static, runs on Alpine too). libjpeg-turbo
# (NEON) comes from Debian's armhf package, unpacked next to it, not installed.
cd "$(dirname "$0")/n9-cam" || exit 1
podman run --rm -v "$PWD":/w:Z -w /w localhost/cheip-n9-builder:latest sh -ec '
if [ ! -f .jpeg/ok ]; then
	rm -rf .jpeg; mkdir .jpeg; cd .jpeg
	apt-get update -qq; apt-get download -qq libjpeg62-turbo-dev:armhf
	dpkg-deb -x libjpeg62-turbo-dev_*.deb .; touch ok; cd ..
fi
J=.jpeg/usr
arm-linux-gnueabihf-gcc -static -O3 -ffast-math -march=armv7-a -mtune=cortex-a8 -mfpu=neon -Wall -Wextra -D__user= \
	-I$J/include -I$J/include/arm-linux-gnueabihf -o n9-cam n9-cam.c $J/lib/arm-linux-gnueabihf/libjpeg.a -lm'
