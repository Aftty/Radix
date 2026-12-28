#version 450
layout(set = A, binding = 0) uniform U { vec4 c; } a;
layout(location = 0) out vec4 color;
void main() { color = a.c; }
