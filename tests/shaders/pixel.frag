// SPDX-License-Identifier: GPL-3.0-only
#version 460
layout(location=0) in vec2 uv;
layout(location=1) noperspective in vec2 screen;
layout(location=0) out vec4 color;
void main() {
    color = vec4(uv, screen);
}
