/* TH-D75 DSP test patch: USB audio carries frame channels 0..9 in turn, one second each.
 * Each second starts with one flat block at level (ch + 1) * 2000 as a marker, then p[i] >> 16 of that channel.
 * Entry replaces the two feeder CALLPs: A4 = ring descriptor, B4 = 24 x s16 source (C ABI args 1 and 2). */
#include <stdint.h>
#define CHAN(b) (((int32_t **)0x1182D1B8)[b])
extern void orig_feeder(void *ring, int16_t *src);
static int16_t buf[24];
static uint32_t blocks;

void chanscan_entry(void *ring, int16_t *src)
{
    uint32_t ch = (blocks / 2000) % 10, i;
    const int32_t *p = CHAN(ch);
    (void)src;
    if (blocks % 2000 == 0 || !p)
        for (i = 0; i < 24; i++) buf[i] = (int16_t)((ch + 1) * 2000);
    else
        for (i = 0; i < 24; i++) buf[i] = (int16_t)(p[i] >> 16);
    blocks++;
    orig_feeder(ring, buf);
}
