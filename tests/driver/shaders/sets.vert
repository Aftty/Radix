#version 450
layout(set = B, binding = 0) readonly buffer In { vec4 p; } b;
void main() { gl_Position = b.p; }
