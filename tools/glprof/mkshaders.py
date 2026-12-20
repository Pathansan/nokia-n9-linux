#!/usr/bin/env python3
"""Derive the SGX530-friendly shaders from femtovg's. usage: mkshaders.py <femtovg opengl dir> <out dir> [opts]
opts: nobias (no mip bias), nodiscard, noscissorradius"""
import sys
src, out, opts = sys.argv[1], sys.argv[2], sys.argv[3:]
fs = open(src + "/main-fs.glsl").read(); vs = open(src + "/main-vs.glsl").read()
def rep(a, b, n=1):
    global fs
    assert fs.count(a) >= 1, a
    fs = fs.replace(a, b) if n == 0 else fs.replace(a, b, n)
# per-pixel matrix products become interpolated values (they are affine, so the result is the same)
rep("varying vec2 fpos;", "varying vec2 fpos;\nvarying vec2 vscissor;\nvarying vec2 vpaint;\nvarying vec2 vimage;")
rep("(scissorMat * vec3(p,1.0)).xy", "vscissor", 0)
rep("vec2 pt = (paintMat * vec3(fpos, 1.0)).xy / extent;", "")
rep("texture2D(tex, pt, -0.5)", "texture2D(tex, vimage, -0.5)")
rep("(paintMat * vec3(fpos, 1.0)).xy", "vpaint", 0)
if "nobias" in opts: rep(", -0.5)", ")", 0)
if "nodiscard" in opts: rep("if (strokeAlpha < strokeThr) discard;", "")
if "noradius" in opts: rep("if (scissorRadius > 0.0) {", "if (false) {")
if "lowp" in opts:
    rep("vec4 paintTexel(vec4 color) {", "lowp vec4 paintTexel(lowp vec4 color) {")
    rep("return color * innerCol;", "return color * lowp vec4(innerCol);" if False else "lowp vec4 tint = innerCol; return color * tint;")
    rep("    vec4 result;", "    lowp vec4 result;"); rep("float strokeAlpha = 1.0;", "lowp float strokeAlpha = 1.0;", 0)
    rep("float scissor = scissorMask(fpos);", "lowp float scissor = scissorMask(fpos);"); rep("vec4 mask = texture2D(glyphtex", "lowp vec4 mask = texture2D(glyphtex")
vs = vs.replace("varying vec2 fpos;", """varying vec2 fpos;
varying vec2 vscissor;
varying vec2 vpaint;
varying vec2 vimage;
uniform vec4 frag[16];""").replace("    fpos = vertex;", """    fpos = vertex;
    vec3 p = vec3(vertex, 1.0);
    vscissor = (mat3(frag[0].xyz, frag[1].xyz, frag[2].xyz) * p).xy;
    vpaint = (mat3(frag[3].xyz, frag[4].xyz, frag[5].xyz) * p).xy;
    vimage = vpaint / frag[9].xy;""")
vs = "precision highp float;\n" + vs
open(out + "/fs.glsl", "w").write(fs); open(out + "/vs.glsl", "w").write(vs)
