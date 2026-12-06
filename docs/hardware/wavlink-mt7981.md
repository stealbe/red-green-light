# Research: CSI on MediaTek MT7981 and a modified mt76 (WAVLINK)

Status: **research only; no WAVLINK firmware is being developed.** Standard OpenWrt is not
considered sufficient. WAVLINK stays an optional experimental platform until a practical need is
shown (see [README.md](README.md)). Sources were read on 2026-12; nothing here was run by us.

## Findings

| # | Finding | Evidence |
|---|---|---|
| 1 | The `mt76` Linux driver supports MT7981 (`mt7915` family, MT7981 = Filogic 820 class SoC with one wireless front end). | mt76 patch "wifi: mt76: mt7915: add support for MT7981" (Daniel Golle); `mt76/mt7915/mcu.c` has `case 0x7981` firmware selection |
| 2 | CSI extraction on MediaTek chips exists as **driver patches to mt76, with no firmware modification**: *MtkCSIdump* (github.com/MtkWifiRev/MtkCSIdump), announced on the OpenWrt forum in Dec 2025 ("CSI Extraction for Mediatek based Wi-Fi chipsets"). Its mt76 changes are based on the patch `1001-wifi-mt76-mt7915-csi-implement-csi-support`. | OpenWrt forum thread 244703; MtkCSIdump README |
| 3 | Reported working on GL.iNet GL-MT6000 (MT7986) and OpenWrt One (MT7981B + MT7976C, OpenWrt 24.10.1 base). Needs MediaTek's firmware blobs (`mt7981_wa.bin`, `mt7981_wm.bin`, …) copied to `/lib/firmware/mediatek/`. | MtkCSIdump README; forum thread |
| 4 | A third-party project (RuView, `docs/mediatek-router-csi.md`) documents a path on a **WAVLINK WL-WN586X3 Rev A (MT7981BA + MT7976CN)** with OpenWrt 24.10.x, a board patch specific to that revision, and a host-side bridge. They label it *experimental*, measured on one board model, "physical-unvalidated", with no sensing-quality claim. | RuView doc (read, not reproduced) |
| 5 | `CSIdump` streams one antenna per UDP datagram and drops RSSI, PPDU mode and transmitter identity; `mt76-vendor … dump csi` gives richer per-chain records (timestamp, transmitter address, RSSI, SNR, bandwidth, I/Q) but as a JSON file. | RuView doc |
| 6 | Each MT7976C radio has two receive chains: a router gives 2×1 CSI per band, not an antenna array. | RuView doc |
| 7 | Stock OpenWrt exposes no CSI on MediaTek. Atheros chips have separate CSI tooling (ath9k/ath10k/ath11k). | OpenWrt forum, earlier research |

## What this means for RLGL

* **Possible, but fragile.** It needs a custom OpenWrt build with an out-of-tree driver patch, a
  board patch tied to a hardware **revision**, and vendor firmware blobs. That conflicts with the
  project rules (no dependency on a router revision or a modified driver), hence *optional and
  experimental*.
* **It fits the architecture without changes.** A router source would be one more `CSIProvider`
  (UDP datagrams or a bridged JSON dump) producing `CSIFrame`. Open mapping questions: the layout
  for MediaTek I/Q (not `lltf-20`: a new `CSILayout` is added, nothing is bent), one frame per
  chain (the contract has no antenna axis yet), and what to do when RSSI or the sender address is
  missing (both nullable / the MAC field would need a documented placeholder).
* **Not started:** WAVLINK firmware, a provider for it, a build recipe. Nothing in the contract or
  the providers refers to MediaTek.

## Questions to settle before any work

1. Which exact WAVLINK model and hardware revision does the team own (the patch is Rev-A-specific)?
2. Is a second, router-based receiver wanted at all, given that two ESP32-S3 already give a link?
3. Who maintains an out-of-tree driver patch against future OpenWrt releases?
4. Can a measured recording from the router be compared with ESP32 recordings (same room, same
   time) to show that it adds anything? This is the practical-need test.

## Sources

* https://forum.openwrt.org/t/csi-extraction-for-mediatek-based-wi-fi-chipsets/244703
* https://github.com/MtkWifiRev/MtkCSIdump
* https://github.com/ruvnet/RuView/blob/main/docs/mediatek-router-csi.md
* https://github.com/openwrt/mt76/blob/master/mt7915/mcu.c
