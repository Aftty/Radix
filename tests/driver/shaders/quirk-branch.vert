#version 450
// Only uniforms decide the branches, so they move to the preamble.
layout(set = 0, binding = 0) uniform U { vec4 v[4]; ivec4 n; } u;
layout(location = 0) out vec4 uv;
void main()
{
   vec4 x = u.v[0];
   if (u.n.x > 3)
      x = sin(u.v[1]) * exp2(u.v[2]) + sqrt(u.v[3]) * log2(u.v[1]) + cos(u.v[2] * u.v[0]);
   uv = x;
   gl_Position = x * float(gl_VertexIndex);
}
