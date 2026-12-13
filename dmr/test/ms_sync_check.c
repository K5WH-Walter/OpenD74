/* Host check for MS-sourced sync reception: ms_sync_check in48k.wav
 * Feeds a 48 kHz discriminator recording of a simplex hotspot into dmr_rx (built with -DDMR_MS_SYNC) and prints
 * the counters. Exit 0 when voice frames and a valid LC were decoded. */
#include <stdio.h>
#include <string.h>
#include "../dmr_rx.h"
static long frames, lcs;
static void on_voice(void *c, char fr[4][24], int burst, int frame) { (void)c; (void)fr; (void)burst; (void)frame; frames++; }
static void on_lc(void *c, int dt, int flco, int fid, uint32_t dst, uint32_t src)
{ (void)c; if (lcs++ < 5) printf("LC dt %d flco %d fid %d dst %u src %u\n", dt, flco, fid, dst, src); }
int main(int argc, char **argv)
{
    static dmr_rx_t rx;
    int16_t b[24];
    FILE *f = argc > 1 ? fopen(argv[1], "rb") : 0;
    if (!f) { fprintf(stderr, "usage: %s in48k.wav\n", argv[0]); return 2; }
    fseek(f, 44, SEEK_SET);
    dmr_rx_init(&rx, on_voice, 0, 0);
    rx.lc_cb = on_lc;
    while (fread(b, 2, 24, f) == 24) dmr_rx_process(&rx, b, 24);
    printf("syncs voice %u data %u, voice bursts %u, frames %ld, LC ok %u bad %u, polarity %+.0f flips %u\n",
           rx.n_sync_voice, rx.n_sync_data, rx.n_voice_bursts, frames, rx.n_lc_ok, rx.n_lc_bad, rx.pol, rx.n_pol_flips);
    return frames > 0 && rx.n_lc_ok > 0 ? 0 : 1;
}
