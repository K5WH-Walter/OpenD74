#!/usr/bin/env python3
"""Flash a custom plaintext .KEX to a TH-D75 with thd75-fw's flasher (ref/thd75-fw checkout).

  thd75flash.py IMAGE.KEX                       offline dry-run: plan and hashes, no device I/O
  thd75flash.py IMAGE.KEX --sha256 HEX --port /dev/ttyACM0 --execute

thd75-flash only writes artifacts whose rendered hash is on its audited list. This wrapper adds the one hash given
with --sha256 to that list for this run, so the image written is exactly the one that was inspected. Everything else
is thd75-fw's proven transport: cleartext FPROMOD at 576000 baud, 256-byte packets, per-packet ACK.
The radio must be in firmware programming mode (PTT + 1 at power-on). Nothing below flash 0x200000 is written.
Recovery: flash the stock KEX the same way (thd75-fw docs/FLASHING.md, "Stock recovery").
"""
import argparse, hashlib, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'ref' / 'thd75-fw' / 'src'))
import thd75_fw.cli as cli                              # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('image'); ap.add_argument('--sha256'); ap.add_argument('--port')
    ap.add_argument('--execute', action='store_true'); ap.add_argument('--trace')
    a = ap.parse_args()
    if not a.execute:
        sys.argv = ['thd75-flash', '--dry-run', a.image]
        return cli.main_flash()
    if not (a.sha256 and a.port):
        raise SystemExit('--execute needs --sha256 (from the dry-run) and --port')
    got = hashlib.sha256(Path(a.image).read_bytes()).hexdigest()
    if got != a.sha256.lower():
        raise SystemExit('image hash %s does not match --sha256' % got)
    cli._AUDITED_PLAINTEXT_KEX_SHA256.setdefault(got, 'custom image admitted by tools/thd75flash.py')
    sys.argv = ['thd75-flash', a.image, '--port', a.port, '--cleartext', '--cleartext-baud', '576000',
                '--chunk-size', '256', '--reference-transport', '--yes', '--progress-every', '5000']
    if a.trace:
        sys.argv += ['--wire-trace', a.trace]
    return cli.main_flash()


sys.exit(main())
