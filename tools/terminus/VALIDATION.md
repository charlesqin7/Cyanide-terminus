# Terminus validation

The Terminus backend in Cyanide is gated by exact machine/build rows in
`Cyanide/kexploit/terminus_backend.m`. It currently admits:

| Device | iOS | Build | Status |
| --- | --- | --- | --- |
| iPhone 11 / 11 Pro / SE (2nd gen) | 27.2.1 | `24B156` | iPhone 11 Pro: Terminus KRW, kernel-header read, bulk session, and fast SpringBoard lookup validated. RemoteCall init is being ported to the Terminus H12 max/exact carriers; the latest build is awaiting a clean on-device run. `iPhone12,1` / `iPhone12,8` use the same A13 offsets and have allproc anchors, but have not been run in Cyanide. |
| iPhone 17 Pro Max (`iPhone18,2`) | 27.0.1 | `24A446` | Validated in Cyanide (Beta 1): kernel read/write, SpringBoard channel, and tweaks confirmed applying on-device. |
| iPhone 18 Pro (`iPhone19,2`) | 27.0.1 | `24A446` | Candidate in Cyanide. The exact-build Terminus profile and its kernel read/write proof are runtime-validated upstream; Cyanide's iPhone19,2 offsets and RemoteCall row are ported from Fluidity, but the SpringBoard/tweak path has not been run on this model yet. |

## Build

```sh
cd Cyanide
CONFIG=Release ARCHS=arm64e ./build.sh
```

The IPA is written to `build/Cyanide-<version>.ipa`.

## iPhone 11 Pro (27.2.1, `24B156`)

1. Install the IPA and open Cyanide. The first run needs network access: the
   Terminus KASLR resolver downloads the exact `24B156` kernelcache from the
   Apple firmware CDN. Later runs reuse the cached image and slide.
2. Tap **Run** and watch the log. A successful startup includes:
   - `[TERMINUS] starting profile=iphone12,3-24B156`
   - `[TERMINUS] ... KASLR ...`
   - `[TERMINUS] KRW_API INIT ready slide=... base=...`
   - `[TERMINUS] KRW_API bulk_session_begin PASS`
   - `[TERMINUS] kernel header probe com.apple.kernel ... magic=0x100000cfeedfacf`
   - `[+] Terminus kernel_base:  ...`
   The `iPhone12,3` target is an ANE per-operation profile, not a socket-carrier
   target. Cyanide opens Terminus's acknowledged bulk `host_statistics64`
   session for reads. Do not expect a `SOCKET_CARRIER` line.
3. The first process lookup used to walk allproc and exceed the 12-second
   RemoteCall init watchdog. The iPhone12,3 profile now resolves SpringBoard
   from `kernproc` (`0xfffffff007c82d90` + slide): `kernproc->le_prev` is
   launchd, and SpringBoard is normally one hop away. The boot anchor found
   `kernproc=0xffffffe20e21a410`, `tail=launchd`, then SpringBoard
   `proc=0xffffffe20e902c30 pid=37` in about 0.5 s.
4. Our own proc still uses the allproc head (`0xfffffff00ad68200` + slide).
   `task_self()` now lazily calls the Terminus `proc_self()` path; without
   that, RemoteCall failed with `invalid self task task=0`.
5. The `proc_find` PID hash descriptor for `24B156` is
   `0xfffffff00ada7058`; the bucket link is `proc+0xa0` and the pid sits at
   `link-0x40`. The separate table at `0xfffffff00ada7068` is a `struct pid`
   hash, not the `proc` hash; do not substitute it for `proc_find`.

## RemoteCall on A13/H12

The RemoteCall init is now past the proc lookup and self-task check. The
remaining work is carrier-specific:

- The H12 max carrier needs both 32-bit lanes of the target qword nonzero. A
  32-bit exact store for the JOP bit at `thread+0x100` is rejected, leaving the
  target unchanged and tripping the 12 s init watchdog.
- The target's `TH_IN_MACH_EXCEPTION` bit at `thread+0xc8` must be cleared with
  `krw_kwrite64_exact(...,0)` and restored with
  `krw_kmax64(...,(1ULL<<32)|options)`, matching the Terminus demo.
- The TRO-dance helper's options, mutex and saved TRO slot must use the max /
  exact / write-buffer carriers rather than raw 16/32-bit writes.

The latest build ports those writes from the Terminus demo into
`Thread.m`, `kutils.m` and `RemoteCall.m`. The next clean on-device run should
retry the `-TerminusSelfTest YES -TerminusRemoteCallSelfTest YES` probe.

## Bulk-session lease (important)

`Documents/bulk_session.open` is written before `krw_kread_bulk_session_begin`
and removed only after `krw_kread_bulk_session_end` succeeds. A clean SIGTERM
shutdown removes it. If Cyanide is killed while a run or the kernel session is
still active, the marker remains and the next launch refuses to initialize
Terminus until the device is rebooted. This guard is deliberate: a stale bulk
host_statistics64 session left by a killed run caused the next `krw_init` to
panic during exact-scratch setup.

## Recommended first SpringBoard test

Use **SBCustomizer** (Settings → Home Screen → SBCustomizer):

- Set **Home columns** to `5` for a five-column Home Screen. Set **Dock icons**
  to `5` (4–7) for a five-icon Dock.
- SBCustomizer is RemoteCall-only and verifies each setter, so a renamed iOS 27
  SpringBoard class or selector fails in the log instead of writing blindly.
- StatBar, NSBar, NiceBarLite, AxonLite, Themer, Live Wallpaper and GravityLite
  depend more heavily on SpringBoard view classes; test them only after the
  basic RemoteCall arm and SBCustomizer layout change work.

The first arm is now fast (the SpringBoard tail lookup is a few reads), but the
H12 carrier writes still need the clean run above. If Cyanide goes to the
background, the arm is refused by design.

## iPhone 17 Pro Max (27.0.1, `24A446`) — validated

Use the same steps. The expected profile is `iphone18,2-24A446`. The kernel
addresses, bulk cache slots and H18 carrier geometry were derived from the
exact `24A446` kernelcache and the device's native H18 models; the HWX CPU
subtype is 10. On-device runs confirmed the full chain, including applying
tweaks through the SpringBoard channel.

## iPhone 18 Pro (27.0.1, `24A446`) — candidate

Use the same steps. The expected profile is `iphone19,2-24A446`.

- The exact `iPhone19,2` / `24A446` Terminus profile is already carried by
  vendored Terminus. Its kernel I/O proof and acknowledged bulk session were
  runtime-validated on iPhone 18 Pro upstream.
- The Cyanide-side `iPhone19,2` / `24A446` RemoteCall row uses the
  `arm64e.x1` layout shared with `iPhone19,4` / `24A94425`, with the
  iPhone19,2-specific `allproc`, PID-hash descriptor, and platform-policy
  globals. The matching values are recorded in
  [Fluidity](https://github.com/RomashkaTea/Fluidity).
- Do not fold iPhone19,2 into the iPhone18,2 H18 values. `iPhone19,2` uses
  `t_tro=0x428`, `ctid=0x500`, `mutex=0x450`, and `ast=0x444`; the H18
  `iPhone18,2` row uses `0x420`, `0x4f8`, `0x448`, and `0x43c`.
- Cyanide enables the exact machine/build row once the Terminus profile is
  found and its own offsets match. A successful run should log
  `[TERMINUS] starting profile=iphone19,2-24A446`; the full SpringBoard tweak
  path still needs an on-device pass before this row can be marked validated.

## What is not yet ported

- Cyanide offsets outside the RemoteCall/primitive set. Tweak-specific
  structures still inherit nearby iOS 26 values where no iOS 27 measurement is
  available, so individual tweaks need validation separately.
- The remaining Terminus profiles without a completed Cyanide offset/tweak
  path stay disabled; a Terminus profile alone is not sufficient for
  admission.

## Community Terminus PR profiles (ported 2026-12-27, untested in Cyanide)

Ported from Revealer-team/Terminus pull requests. Each was runtime-validated
by its PR author on the physical device (except where noted); none has been
run with Cyanide. Offsets were trusted from the PR, not re-derived from the
kernelcache here. Treat every row as a candidate until a tester posts a clean
Terminus Offset Probe.

| Device | iOS | Build | RemoteCall | Source | Upstream evidence |
| --- | --- | --- | --- | --- | --- |
| iPhone 15 Pro (`iPhone16,1`) | 27.0.1 | `24A446` | yes (shares the `iPhone16,2` block and kernelcache) | PR #33 | KRW proof + animated SpringBoard overlay, `getpid=37`, exact restore |
| iPhone 17 (`iPhone18,3`) | 27.2.1 | `24B156` | yes (own block) | PR #34 | KRW proof + SpringBoard overlay on two boots |
| iPhone Air (`iPhone18,4`) | 27.2.1 | `24B156` | no | PR #38 | KRW proof via the Fluidity adapter; kernel R/W only |
| iPhone 14 Pro (`iPhone15,2`) | 27.2 | `24B119` | no | PR #37 | KRW proof on device (`capabilities=0xbff`) |
| iPhone 14 Pro (`iPhone15,2`) | 27.2.1 | `24B156` | no | PR #37 | offsets-verified, on-device validation pending |

Notes:

- `iPhone16,1` reuses the kernel-R/W profile, RemoteCall block and completed
  model-load acceptance of `iPhone16,2` / 24A446 (identical kernelcache,
  sha256 `71d3232a…feea6f243`). Its only device-specific change is a larger
  KASLR squeeze headroom (1536 MiB), because the 15 Pro jetsams earlier than
  the Pro Max during the disclosure fill.
- `iPhone18,4` and both `iPhone15,2` rows carry a kernel-R/W profile but **no
  RemoteCall offset table**, so SpringBoard tweaks cannot inject yet; kernel
  read/write and the offset probe run. RemoteCall offsets for these still have
  to be derived (see `tools/terminus/rcfinder`).
- `iPhone15,2` is A16 (HWX subtype 6) and reuses the existing subtype-6
  carriers shared with `iPhone15,3`; no new templates were added.
