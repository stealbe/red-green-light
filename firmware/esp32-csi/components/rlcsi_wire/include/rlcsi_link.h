/*
 * What the sender and the receiver must agree on (and nothing else): the sender's MAC, which is
 * how the receiver recognises its own packets among everything else on the air.
 */
#ifndef RLCSI_LINK_H
#define RLCSI_LINK_H

#include "sdkconfig.h"

/* Locally administered (bit 1 of the first byte set), so it can never clash with a real vendor MAC. */
#define RLCSI_SENDER_MAC {0x1a, 0x00, 0x00, 0x00, 0x00, 0x01}

/*
 * Chips whose Wi-Fi driver configures bands and bandwidths per band (ESP32-C5 / C61, ESP-IDF >= 5.5).
 * ESP32-C6 has yet another CSI configuration structure and is not supported.
 */
#if CONFIG_IDF_TARGET_ESP32C5 || CONFIG_IDF_TARGET_ESP32C61
#define RLCSI_TARGET_NEW_BAND_API 1
#else
#define RLCSI_TARGET_NEW_BAND_API 0
#endif

#if CONFIG_IDF_TARGET_ESP32C6
#error "ESP32-C6 is not supported by the RLGL CSI firmware (different CSI configuration)."
#endif

#endif
