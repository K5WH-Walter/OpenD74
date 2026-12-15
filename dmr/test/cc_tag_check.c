/* host check for name_cc and the UR "C<n>" colour-code suffix (dmr/arm/urparse.h): cc -o cc_tag_check cc_tag_check.c && ./cc_tag_check */
#include <stdint.h>
#include <string.h>
#include <assert.h>
#include <stdio.h>
static uint8_t ur[8];
#define UR_CALL(b) ((const volatile uint8_t *)ur)
#include "../arm/urparse.h"
static int t(const char *s) { uint8_t n[16]; memset(n, ' ', 16); memcpy(n, s, strlen(s) < 16 ? strlen(s) : 16); return name_cc(n); }
static urmode_t u(const char *s) { urmode_t m; memset(ur, 0, 8); memcpy(ur, s, strlen(s) < 8 ? strlen(s) : 8); parse_ur(0, &m); return m; }
#define UR(s, K, F, S, D, C) do { urmode_t m = u(s); if (m.kind != K || (K && (m.flco != F || m.slot != S || m.dst != D || m.cc != C))) { \
    printf("FAIL %-8s kind=%d flco=%d slot=%d dst=%u cc=%d\n", s, m.kind, m.flco, m.slot, m.dst, m.cc); return 1; } } while (0)
int main(void)
{
    UR("TG91", 1, 0, 2, 91, -1);
    UR("TG91C3", 1, 0, 2, 91, 3);
    UR("T98006C3", 1, 0, 2, 98006, 3);
    UR("T98006", 1, 0, 2, 98006, -1);
    UR("TG91/1C7", 1, 0, 1, 91, 7);
    UR("T91/1C12", 1, 0, 1, 91, 12);
    UR("PC9990C5", 1, 3, 2, 9990, 5);
    UR("PC9990", 1, 3, 2, 9990, -1);
    UR("TG91C0", 1, 0, 2, 91, 0);
    UR("TG91C15", 1, 0, 2, 91, 15);
    UR("TG91C16", 0, 0, 0, 0, 0);       /* out of range: stays D-STAR */
    UR("TG91C", 0, 0, 0, 0, 0);
    UR("TG91C3/1", 0, 0, 0, 0, 0);      /* timeslot goes before the colour code */
    UR("TG91/12", 0, 0, 0, 0, 0);
    UR("CQCQCQ", 0, 0, 0, 0, 0);
    UR("NX202/3", 3, 0, 3, 202, -1);
    assert(t("DMR hs") == -1);
    assert(t("DMR CC0") == 0);
    assert(t("DMR W2XYZ CC3") == 3);
    assert(t("cc12 DMR") == 12);
    assert(t("DMR CC15 x") == 15);
    assert(t("DMR CC16") == -1);
    assert(t("DMR ACC3") == -1);
    assert(t("DMR CC") == -1);
    assert(t("DMR rptr     CC7") == 7);      /* tag ends at the 16th character */
    assert(t("DMR rptr      CC7") == -1);     /* digit would be the 17th */
    puts("PASS");
    return 0;
}
