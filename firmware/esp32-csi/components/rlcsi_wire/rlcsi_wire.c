#include "rlcsi_wire.h"

#include <string.h>

uint32_t rlcsi_crc32(const uint8_t *data, size_t len)
{
    uint32_t crc = 0xFFFFFFFFu;
    for (size_t i = 0; i < len; i++) {
        crc ^= data[i];
        for (int bit = 0; bit < 8; bit++) {
            crc = (crc >> 1) ^ (0xEDB88320u & (uint32_t)(-(int32_t)(crc & 1u)));
        }
    }
    return ~crc;
}

size_t rlcsi_encoded_size(uint16_t iq_len)
{
    return (size_t)RLCSI_HEADER_SIZE + iq_len + RLCSI_CRC_SIZE;
}

static void put_u16(uint8_t *p, uint16_t v)
{
    p[0] = (uint8_t)v;
    p[1] = (uint8_t)(v >> 8);
}

static void put_u32(uint8_t *p, uint32_t v)
{
    for (int i = 0; i < 4; i++) {
        p[i] = (uint8_t)(v >> (8 * i));
    }
}

static void put_u64(uint8_t *p, uint64_t v)
{
    for (int i = 0; i < 8; i++) {
        p[i] = (uint8_t)(v >> (8 * i));
    }
}

size_t rlcsi_encode(const rlcsi_frame_t *frame, uint8_t *out, size_t cap)
{
    if (frame == NULL || out == NULL || (frame->iq == NULL && frame->iq_len != 0) ||
        frame->iq_len > RLCSI_MAX_IQ) {
        return 0;
    }
    const size_t total = rlcsi_encoded_size(frame->iq_len);
    if (cap < total) {
        return 0;
    }
    memcpy(out, "RLCS", 4);
    out[4] = RLCSI_VERSION;
    out[5] = frame->first_word_invalid ? RLCSI_FLAG_FIRST_WORD_INVALID : 0;
    put_u16(out + 6, frame->iq_len);
    put_u32(out + 8, frame->sequence);
    put_u64(out + 12, frame->device_timestamp_us);
    memcpy(out + 20, frame->sender_mac, 6);
    out[26] = frame->channel;
    out[27] = frame->bandwidth_mhz;
    out[28] = (uint8_t)frame->rssi_dbm;
    out[29] = (uint8_t)frame->noise_floor_dbm;
    out[30] = frame->layout_id;
    out[31] = 0;
    if (frame->iq_len != 0) {
        memcpy(out + RLCSI_HEADER_SIZE, frame->iq, frame->iq_len);
    }
    put_u32(out + RLCSI_HEADER_SIZE + frame->iq_len, rlcsi_crc32(out, RLCSI_HEADER_SIZE + frame->iq_len));
    return total;
}
