#version 450
// Skinning: the whole array is pushed, far beyond 256 constants.
layout(set = 0, binding = 0) uniform U { vec4 bone[400]; } u;
layout(location = 0) out vec4 uv;
void main()
{
   uv = u.bone[gl_VertexIndex] + u.bone[399] * sin(u.bone[7]);
   gl_Position = uv;
}
