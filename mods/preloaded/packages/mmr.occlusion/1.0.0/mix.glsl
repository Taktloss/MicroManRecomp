/* The picture with the shadows. The mask keeps them off the displays.
 * Writing on the half transparent boxes counts as the ground behind it; it is
 * white, and white stays white. */
void main() {
    vec3 c = texelFetch(u_tex, ivec2(gl_FragCoord.xy) - u_org, 0).rgb;
    float a = mix(1.0, textureLod(u_ao, v_uv, 0.0).r, textureLod(u_mask, v_uv, 0.0).r);
    a = mix(a, 1.0, smoothstep(0.55, 0.85, min(c.r, min(c.g, c.b))));
    o = vec4(c * a, 1.0);
}
