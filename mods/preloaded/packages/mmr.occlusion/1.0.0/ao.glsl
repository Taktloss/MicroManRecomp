/* Ambient occlusion from the depth of the picture. Red: light, 1 = open.
 * Green and blue: distance, for the blur. */
/* The depth comes stretched to the window. Where the window is finer, several points of it are one
 * point of the drawn picture. The middle of that one is meant, or flat ground gets steps, and from
 * them stripes. u_grid: points of the drawn picture across in 4:3 and down, and their number per
 * point of the game; of those a wide picture has an even number across, as the renderer rounds. */
vec2 grid() {
    float across = floor(u_grid.x * u_proj.w * 0.375 / u_grid.z + 0.5) * 2.0 * u_grid.z;
    return min(vec2(across, u_grid.y), vec2(textureSize(u_depth, 0)));
}
vec3 place(vec2 uv) {
    vec2 g = grid();
    uv = (floor(uv * g) + 0.5) / g;
    float z = textureLod(u_depth, uv, 0.0).r;
    return vec3((uv - u_proj.yz) * vec2(u_proj.w, 1.0) * u_proj.x, 1.0) * z;
}
vec2 pack(float z) { float d = clamp(z / 65536.0, 0.0, 0.9999) * 255.0; return vec2(floor(d) / 255.0, fract(d)); }
void main() {
    vec3 p = place(v_uv);
    if (p.z <= 0.0) { o = vec4(1.0, 0.0, 0.0, 1.0); return; }
    vec2 e = max(u_rcp, 1.0 / grid());
    vec3 r = place(v_uv + vec2(e.x, 0.0)), l = place(v_uv - vec2(e.x, 0.0));
    vec3 u = place(v_uv + vec2(0.0, e.y)), d = place(v_uv - vec2(0.0, e.y));
    vec3 dx = abs(r.z - p.z) < abs(p.z - l.z) ? r - p : p - l;
    vec3 dy = abs(u.z - p.z) < abs(p.z - d.z) ? u - p : p - d;
    vec3 n = normalize(cross(dy, dx));            /* towards the camera: z < 0 */
    if (n.z > 0.0) n = -n;
    float reach = u_radius * u_proj.x * p.z;      /* the same size on the picture everywhere */
    float turn = fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(0.06711056, 0.00583715)))) * 6.2831853;
    float sum = 0.0;
    const int N = 16;
    for (int i = 0; i < N; i++) {
        float k = (float(i) + 0.5) / float(N), a = turn + float(i) * 2.3999632;
        vec2 q = v_uv + vec2(cos(a) / u_proj.w, sin(a)) * k * u_radius;
        if (q != clamp(q, 0.0, 1.0)) continue;    /* nothing is known beside the picture */
        vec3 s = place(q);
        if (s.z <= 0.0) continue;
        vec3 v = s - p;
        float dist = length(v);
        float near = clamp(1.0 - dist * dist / (4.0 * reach * reach), 0.0, 1.0);
        sum += max(dot(v, n) / (dist + 1e-3) - 0.06, 0.0) * near;
    }
    /* u_power: how dark it gets at most. In a deep corner everything around is near; it must not turn black. */
    o = vec4(1.0 - u_power * (1.0 - exp(-7.0 * sum / float(N))), pack(p.z), 1.0);
}
