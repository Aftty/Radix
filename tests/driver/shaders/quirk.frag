#version 450
layout(set = 0, binding = 0) uniform U { vec4 v[4]; } u;
layout(set = 1, binding = 0) uniform sampler2D tex;
layout(location = 0) in vec4 uv;
layout(location = 0) out vec4 c;
void main()
{
   // Coordinates, gradients and level come from different places.
   c = textureGrad(tex, vec2(uv.y * uv.x, uv.z), vec2(uv.w, u.v[0].x), vec2(u.v[1].y, uv.x + uv.w)) + uv;
}
