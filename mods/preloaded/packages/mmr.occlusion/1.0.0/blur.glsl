/* Smooths the shadows, but not across the edge of a thing: only where the distance is about the same. */
float far(vec4 c) { return (c.g + c.b / 255.0) * 65536.0; }
void main() {
    vec4 c = textureLod(u_ao, v_uv, 0.0);
    float z = far(c), sum = c.r, w = 1.0;
    for (int i = -4; i <= 4; i++) {
        if (i == 0) continue;
        vec4 s = textureLod(u_ao, v_uv + u_dir * u_rcp * float(i), 0.0);
        float k = exp(-float(i * i) / 10.0) * max(0.0, 1.0 - abs(far(s) - z) / (0.02 * z + 1.0));
        sum += s.r * k; w += k;
    }
    o = vec4(sum / w, c.gb, 1.0);
}
