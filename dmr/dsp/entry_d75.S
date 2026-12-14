; TH-D75 variant of entry.S (far call to dmr_process). TH-D74 DSP patch entry: replaces the stock USB feeder call sites.
; In:  A4 = feeder ring descriptor, B4 = 24 x s16 source samples, B3 = return address.
; Switches to a private stack (the firmware's stack size is unknown and the
; vocoder needs ~2 KB of locals), calls dmr_process(ring, src) -> A4 = samples
; to feed, restores the original stack and tail-jumps to the stock feeder
; 0x11815420 with A4 = ring, B4 = samples (it returns straight to our caller).
        .text
        .global dmr_hook
        .global dmr_old_sp
dmr_hook:
        mvkl    .S1     dmr_old_sp, A1
        mvkh    .S1     dmr_old_sp, A1
        stw     .D1T2   B15, *A1                ; save firmware SP
        mvkl    .S2     dmr_stack_top, B15
        mvkh    .S2     dmr_stack_top, B15
        nop     1
        addk    .S2     -16, B15                ; frame: [SP+4]=B3, [SP+8]=A4
        stw     .D2T2   B3, *+B15(4)
        stw     .D2T1   A4, *+B15(8)
        mvkl    .S2     dmr_process, B5         ; far call: the code is in DDR on the D75
        mvkh    .S2     dmr_process, B5
        mvkl    .S2     dmr_hook_ret, B3
        mvkh    .S2     dmr_hook_ret, B3
        b       .S2     B5                      ; A4 = ring, B4 = src  ->  A4 = out
        nop     5
dmr_hook_ret:
        mv      .L2X    A4, B4                  ; samples to feed
        ldw     .D2T1   *+B15(8), A4            ; ring
        ldw     .D2T2   *+B15(4), B3            ; original return address
        mvkl    .S1     dmr_old_sp, A1
        mvkh    .S1     dmr_old_sp, A1
        ldw     .D1T2   *A1, B15                ; back to the firmware stack
        nop     4
        b       .S2     orig_feeder
        nop     5

        .bss
        .align  8
dmr_old_sp:
        .space  8

; DMR TX: replaces the TX dispatcher's CALLP to the analog FM chain 0x118067c0
; (A4 = obj, B4 = out int16[24], A6 = in, B6 = flag, B3 = return).
; Runs dmr_txmod_c(obj, out, in, flag) on a private stack; it calls the stock chain itself.
        .text
        .global dmr_txmod
dmr_txmod:
        mvkl    .S1     dmr_tx_old_sp, A1
        mvkh    .S1     dmr_tx_old_sp, A1
        stw     .D1T2   B15, *A1
        mvkl    .S2     dmr_txstack_top, B15
        mvkh    .S2     dmr_txstack_top, B15
        nop     1
        addk    .S2     -16, B15
        stw     .D2T2   B3, *+B15(4)
        mvkl    .S2     dmr_txmod_c, B5         ; C code lives in DDR: out of CALLP range
        mvkh    .S2     dmr_txmod_c, B5
        mvkl    .S2     txmod_ret, B3
        mvkh    .S2     txmod_ret, B3
        b       .S2     B5
        nop     5
txmod_ret:
        ldw     .D2T2   *+B15(4), B3
        mvkl    .S1     dmr_tx_old_sp, A1
        mvkh    .S1     dmr_tx_old_sp, A1
        ldw     .D1T2   *A1, B15
        nop     4
        b       .S2     B3
        nop     5

; DV: same, replaces the CALLP to the D-STAR generator 0x1180d620 (A4 obj, B4 out, A6 in)
        .text
        .global dmr_txmod_dv
dmr_txmod_dv:
        mvkl    .S1     dmr_tx_old_sp, A1
        mvkh    .S1     dmr_tx_old_sp, A1
        stw     .D1T2   B15, *A1
        mvkl    .S2     dmr_txstack_top, B15
        mvkh    .S2     dmr_txstack_top, B15
        nop     1
        addk    .S2     -16, B15
        stw     .D2T2   B3, *+B15(4)
        mvkl    .S2     dmr_txmod_dv_c, B5         ; C code lives in DDR: out of CALLP range
        mvkh    .S2     dmr_txmod_dv_c, B5
        mvkl    .S2     txmod_dv_ret, B3
        mvkh    .S2     txmod_dv_ret, B3
        b       .S2     B5
        nop     5
txmod_dv_ret:
        ldw     .D2T2   *+B15(4), B3
        mvkl    .S1     dmr_tx_old_sp, A1
        mvkh    .S1     dmr_tx_old_sp, A1
        ldw     .D1T2   *A1, B15
        nop     4
        b       .S2     B3
        nop     5

        .bss
        .align  8
dmr_tx_old_sp:
        .space  8

; TX pack: the D75 Swi body reaches the stock TX pack 0x11818E80 with two plain B instructions (0x11814D2C,
; 0x11814D38; A4 = frame struct, B4 = ping-pong, B3 = 0x11814D4C, all set by the time the branch lands).
; Both are retargeted here; dmr_txpack is in DDR, out of B range, and returns through B3 like the stock routine.
        .text
        .global dmr_txpack_l2
dmr_txpack_l2:
        mvkl    .S2     dmr_txpack, B5
        mvkh    .S2     dmr_txpack, B5
        b       .S2     B5
        nop     5

; TX dispatcher: replaces the Swi body's CALLP at 0x11814D20 (to trampoline 0x118287C0 -> dispatcher 0x11813D20,
; no arguments). Runs the stock dispatcher on the stock stack, then d75_tx_post() on the private TX stack.
        .text
        .global d75_txdisp
d75_txdisp:
        stw     .D2T2   B3, *B15--(8)
        mvkl    .S2     0x118287C0, B5
        mvkh    .S2     0x118287C0, B5
        mvkl    .S2     d75_tx_ret1, B3
        mvkh    .S2     d75_tx_ret1, B3
        b       .S2     B5
        nop     5
d75_tx_ret1:
        mvkl    .S1     dmr_tx_old_sp, A1
        mvkh    .S1     dmr_tx_old_sp, A1
        stw     .D1T2   B15, *A1
        mvkl    .S2     dmr_txstack_top, B15
        mvkh    .S2     dmr_txstack_top, B15
        nop     1
        addk    .S2     -16, B15
        mvkl    .S2     d75_tx_post, B5
        mvkh    .S2     d75_tx_post, B5
        mvkl    .S2     d75_tx_ret2, B3
        mvkh    .S2     d75_tx_ret2, B3
        b       .S2     B5
        nop     5
d75_tx_ret2:
        mvkl    .S1     dmr_tx_old_sp, A1
        mvkh    .S1     dmr_tx_old_sp, A1
        ldw     .D1T2   *A1, B15
        nop     4
        ldw     .D2T2   *++B15(8), B3
        nop     4
        b       .S2     B3
        nop     5
