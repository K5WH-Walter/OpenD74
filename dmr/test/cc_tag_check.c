/* host check for name_cc (dmr/arm/urparse.h): cc -o cc_tag_check cc_tag_check.c && ./cc_tag_check */
#include <stdint.h>
#include <string.h>
#include <assert.h>
#include <stdio.h>
static uint8_t ur[8];
#define UR_CALL(b) ((const volatile uint8_t *)ur)
#include "../arm/urparse.h"
static int t(const char *s) { uint8_t n[16]; memset(n, ' ', 16); memcpy(n, s, strlen(s) < 16 ? strlen(s) : 16); return name_cc(n); }
int main(void)
{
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
