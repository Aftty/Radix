#version 450
// The preamble of this stage prefetches the texture descriptor.
layout(set = 0, binding = 0) uniform U { vec4 v[4]; } u;
layout(set = 1, binding = 0) uniform sampler2D tex;
layout(location = 0) out vec4 uv;
void main()
{
   uv = textureLod(tex, vec2(gl_VertexIndex) * u.v[1].xy, 0.0);
   gl_Position = uv + u.v[0];
}
