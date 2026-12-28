#version 450
layout(location = 0) in vec4 pos;
layout(set = 1, binding = 0, std430) readonly buffer In { vec4 delta; } b;
void main() { gl_Position = pos + b.delta; }
