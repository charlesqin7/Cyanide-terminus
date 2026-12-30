#!/usr/bin/env python3
"""The socket carrier close path must empty XNU's sockbuf, not fake a send.

Beta 7 restored the six saved queue words with one last send(). That left the
kernel with a fake mbuf and sb_mbcnt == 0; closing the socket then panicked in
sbflush (uipc_socket2.c:1768). The close path must write the saved queue words
back directly and never append another mbuf.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = (ROOT / "Cyanide/terminus/sources/krw/krw_socket.m").read_text(encoding="utf-8")


def method_body(signature, end_marker):
    start = SRC.index(signature)
    start = SRC.index("{", start)
    return SRC[start:SRC.index(end_marker, start)]


close = method_body("- (BOOL)closeStableSocketCarrierWithError:(NSError **)error",
                    "\n@end")
assert "for (unsigned index = 0; index < 6; ++index)" in close
assert "zero64AtAddress:" in close
assert "write64ExactAtAddress:" in close
assert "finalQueue" not in close
assert "send(" not in close   # no final-send fake mbuf
assert close.index("for (unsigned index = 0; index < 6; ++index)") < close.index("_socket.queueRestored = YES")
assert "getsockopt(_socket.fds[1], SOL_SOCKET, SO_RCVBUF" in close
assert "stable socket receive limits did not restore" in close
print("terminus socket close ok")
