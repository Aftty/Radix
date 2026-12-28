// SPDX-License-Identifier: GPL-3.0-only
#version 460
layout(location=0) in vec2 pos;
layout(location=0) flat out ivec4 params;
void main() {
    params = ivec4(gl_BaseVertex, gl_BaseInstance, gl_DrawID, gl_InstanceIndex);
    gl_Position = vec4(pos, 0.0, 1.0);
}
