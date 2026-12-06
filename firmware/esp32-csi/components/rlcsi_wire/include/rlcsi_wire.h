/*
 * RLCSI v1 wire frame (receiver -> host). Portable C: no ESP-IDF dependency, so the same code is
 * compiled on a PC and compared byte for byte with the Python decoder (core/tests).
 * Layout: see core/src/rlgl_core/csi/wire.py (all integers little-endian).
 */
#ifndef RLCSI_WIRE_H
#define RLCSI_WIRE_H

#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define RLCSI_VERSION 1
#define RLCSI_HEADER_SIZE 32
#define RLCSI_CRC_SIZE 4
#define RLCSI_MAX_IQ 1024
#define RLCSI_LAYOUT_LLTF_20 1
#define RLCSI_LLTF_20_IQ_BYTES 128
#define RLCSI_NOISE_UNKNOWN (-128)
#define RLCSI_RSSI_UNKNOWN 1 /* positive = unknown (a real RSSI is <= 0 dBm) */
#define RLCSI_FLAG_FIRST_WORD_INVALID 0x01

typedef struct {
    uint32_t sequence;
    uint64_t device_timestamp_us;
    uint8_t sender_mac[6];
    uint8_t channel;
    uint8_t bandwidth_mhz; /* 20 / 40 / 80 */
    int8_t rssi_dbm;
    int8_t noise_floor_dbm;
    uint8_t layout_id; /* RLCSI_LAYOUT_* */
    uint8_t first_word_invalid;
    const int8_t *iq; /* imag, real pairs, as the radio reports them */
    uint16_t iq_len;
} rlcsi_frame_t;

/* CRC-32 (IEEE 802.3), identical to zlib.crc32. */
uint32_t rlcsi_crc32(const uint8_t *data, size_t len);

/* Total encoded size of a frame with iq_len bytes of I/Q. */
size_t rlcsi_encoded_size(uint16_t iq_len);

/* Encodes into out. Returns the number of bytes written, or 0 if cap is too small / input invalid. */
size_t rlcsi_encode(const rlcsi_frame_t *frame, uint8_t *out, size_t cap);

#ifdef __cplusplus
}
#endif

#endif
