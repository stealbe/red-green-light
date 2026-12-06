/*
 * Host harness: encodes a fixed frame with the firmware's encoder and prints it as hex, one line.
 * core/tests/test_csi_firmware_wire.py compiles this and compares the bytes with the Python encoder.
 * argv[1] selects the case: "full" (all fields known) or "unknown" (RSSI / noise floor unknown).
 */
#include <stdio.h>
#include <string.h>

#include "rlcsi_wire.h"

int main(int argc, char **argv)
{
    int8_t iq[RLCSI_LLTF_20_IQ_BYTES];
    for (int i = 0; i < RLCSI_LLTF_20_IQ_BYTES; i++) {
        iq[i] = (int8_t)(i * 3 - 100);
    }
    rlcsi_frame_t frame = {
        .sequence = 0xFFFFFFF0u,
        .device_timestamp_us = 0x0102030405060708ull,
        .sender_mac = {0x1a, 0x00, 0x00, 0x00, 0x00, 0x2b},
        .channel = 11,
        .bandwidth_mhz = 20,
        .rssi_dbm = -57,
        .noise_floor_dbm = -96,
        .layout_id = RLCSI_LAYOUT_LLTF_20,
        .first_word_invalid = 1,
        .iq = iq,
        .iq_len = RLCSI_LLTF_20_IQ_BYTES,
    };
    if (argc > 1 && strcmp(argv[1], "unknown") == 0) {
        frame.rssi_dbm = RLCSI_RSSI_UNKNOWN;
        frame.noise_floor_dbm = RLCSI_NOISE_UNKNOWN;
        frame.first_word_invalid = 0;
    }
    uint8_t out[RLCSI_HEADER_SIZE + RLCSI_MAX_IQ + RLCSI_CRC_SIZE];
    size_t n = rlcsi_encode(&frame, out, sizeof out);
    if (n == 0) {
        return 1;
    }
    /* too small a buffer and invalid input must be refused, not truncated */
    if (rlcsi_encode(&frame, out, n - 1) != 0) {
        return 2;
    }
    frame.iq_len = RLCSI_MAX_IQ + 1;
    if (rlcsi_encode(&frame, out, sizeof out) != 0) {
        return 3;
    }
    frame.iq_len = RLCSI_LLTF_20_IQ_BYTES;
    n = rlcsi_encode(&frame, out, sizeof out);
    for (size_t i = 0; i < n; i++) {
        printf("%02x", out[i]);
    }
    printf("\n");
    return 0;
}
