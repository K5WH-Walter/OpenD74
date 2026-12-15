/* UR-field mode selector, shared by ui.c (D74) and callerid.c (D75). Needs UR_CALL(band) defined by the includer. */
/* ---- UR-field mode selector ---- */
typedef struct { int kind, flco, slot, cc; uint32_t dst, dst2; } urmode_t;   /* cc: DMR colour code from a UR
                                                                                "C<n>" suffix, -1 = none */   /* kind 0 D-STAR, 1 DMR, 2 YSF, 3 NXDN (slot = RAN),
                                                                         4 M17 (dst/dst2 = destination text, 5 chars),
                                                                         5 P25 (dst = talkgroup, or unit ID with flco 1;
                                                                           src = DMR ID) */

static void parse_ur(uint32_t band, urmode_t *m)
{
    char u[9];
    int n = 0, i = 0, nd = 0;
    uint32_t v = 0;
    while (n < 8) { char c = (char)UR_CALL(band)[n]; if (!c) break; u[n++] = c; }
    while (n && u[n - 1] == ' ') n--;
    u[n] = 0;
    m->kind = 0; m->flco = 0; m->slot = 2; m->cc = -1; m->dst = 0; m->dst2 = 0;
    if (n > 3 && u[0] == 'M' && u[1] == '1' && u[2] == '7') {
        /* M17: "M17ECHO" (the hotspot gateway's echo), "M17672E" (reflector M17-672 E), "M17ALL" (broadcast).
           A bare "M17" is not a target (no accidental broadcast to the linked reflector): stays D-STAR */
        for (i = 3; i < n && i < 8; i++) {
            uint32_t c = (uint8_t)u[i];
            if (i - 3 < 4) m->dst |= c << (8 * (i - 3)); else m->dst2 |= c << (8 * (i - 7));
        }
        m->kind = 4;
        return;
    }
    if (n >= 2 && u[0] == 'U') {
        /* P25 unit-to-unit call: "U" + 1..7 digits (a DMR ID); "U" + anything else stays D-STAR */
        for (i = 1; i < n && u[i] >= '0' && u[i] <= '9'; i++, nd++) v = v * 10u + (uint32_t)(u[i] - '0');
        if (i == n && v - 1u < 16777215u) { m->kind = 5; m->flco = 1; m->dst = v; }
        return;
    }
    if (n > 3 && u[0] == 'P' && u[1] == '2' && u[2] == '5') {
        /* P25: "P2510" = talkgroup 10 (the hotspot gateway's parrot), up to "P2565535". Takes "P25..." from the DMR
           private-call form below (DMR IDs 25xxxxx: write a shorter form or use another target) */
        for (i = 3; i < n && u[i] >= '0' && u[i] <= '9'; i++, nd++) v = v * 10u + (uint32_t)(u[i] - '0');
        if (i == n && nd && v <= 65535u) { m->kind = 5; m->dst = v; }
        return;
    }
    if (n >= 3 && u[0] == 'Y' && u[1] == 'S' && u[2] == 'F') {
        for (i = 3; i < n && u[i] >= '0' && u[i] <= '9'; i++) v = v * 10u + (uint32_t)(u[i] - '0');
        if (i == n && v < 100) { m->kind = 2; m->dst = v; }
        return;
    }
    if (n >= 3 && u[0] == 'N' && u[1] == 'X') {
        /* NXDN: "NX202" talk group, "NXPC41280" unit, optional "/r" RAN suffix (default 1) */
        int ran = 1;
        i = 2;
        if (u[2] == 'P' && u[3] == 'C') { m->flco = 3; i = 4; }
        for (; i < n && u[i] >= '0' && u[i] <= '9'; i++, nd++) v = v * 10u + (uint32_t)(u[i] - '0');
        if (!nd || v == 0 || v > 65535u) { m->flco = 0; return; }
        if (i + 2 <= n && u[i] == '/') {
            int r = 0, k = i + 1;
            for (; k < n && u[k] >= '0' && u[k] <= '9'; k++) r = r * 10 + (u[k] - '0');
            if (k != n || k == i + 1 || r > 63) { m->flco = 0; return; }
            ran = r; i = k;
        }
        if (i != n) { m->flco = 0; return; }
        m->kind = 3; m->dst = v; m->slot = ran;
        return;
    }
    if (u[0] == 'T') m->flco = 0; else if (u[0] == 'P') m->flco = 3; else return;
    i = 1;
    if (u[1] == (m->flco ? 'C' : 'G')) i = 2;
    for (; i < n && u[i] >= '0' && u[i] <= '9'; i++, nd++) v = v * 10u + (uint32_t)(u[i] - '0');
    if (!nd || v == 0 || v > 16777215u) return;
    if (i + 2 <= n && u[i] == '/' && (u[i + 1] == '1' || u[i + 1] == '2')) { m->slot = u[i + 1] - '0'; i += 2; }
    if (i + 2 <= n && u[i] == 'C') {
        /* colour code suffix (K5WH): "TG91C3", "T98006C3", "TG91/1C7", "PC9990C5"; 0..15, 1 or 2 digits */
        int k = i + 1, cc = 0;
        for (; k < n && k < i + 3 && u[k] >= '0' && u[k] <= '9'; k++) cc = cc * 10 + (u[k] - '0');
        if (k != n || cc > 15) return;
        m->cc = cc; i = k;
    }
    if (i != n) return;
    m->kind = 1; m->dst = v;
}

/* DMR colour code from a memory name (16 chars): "CC" + 1..2 digits at the start or after a space, 1..15.
   0..15. -1 = no tag. */
__attribute__((unused)) static int name_cc(const volatile uint8_t *n)
{
    int i;
    for (i = 0; i + 2 < 16; i++) {
        uint32_t v;
        if ((i && n[i - 1] != ' ') || (n[i] | 0x20) != 'c' || (n[i + 1] | 0x20) != 'c') continue;
        if (n[i + 2] < '0' || n[i + 2] > '9') continue;
        v = (uint32_t)(n[i + 2] - '0');
        if (i + 3 < 16 && n[i + 3] >= '0' && n[i + 3] <= '9') v = v * 10u + (uint32_t)(n[i + 3] - '0');
        return v <= 15u ? (int)v : -1;
    }
    return -1;
}
