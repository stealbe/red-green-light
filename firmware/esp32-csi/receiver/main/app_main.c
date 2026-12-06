/*
 * RLGL CSI receiver: listens for the sender's ESP-NOW packets, takes a CSI measurement from each
 * and streams it to the PC over the USB-UART as RLCSI v1 binary frames (921600 baud).
 *
 * Based on the official Espressif esp-csi "csi_recv" example (Apache-2.0).
 * The Wi-Fi callback only filters, encodes into a fixed buffer and queues; a separate task owns
 * the UART. If the PC cannot keep up, frames are dropped here and counted, never blocked on.
 *
 * Only one board is needed for the CSI side: the same ESP32-S3 may later also drive the game
 * lights (see docs/hardware/single-board.md); that is not implemented here.
 *
 * STATUS: built in CI (firmware workflow); NOT yet run on hardware.
 */
#include <stdint.h>
#include <string.h>

#include "driver/uart.h"
#include "esp_event.h"
#include "esp_log.h"
#include "esp_mac.h"
#include "esp_netif.h"
#include "esp_now.h"
#include "esp_wifi.h"
#include "freertos/FreeRTOS.h"
#include "freertos/queue.h"
#include "freertos/task.h"
#include "nvs_flash.h"

#include "rlcsi_link.h"
#include "rlcsi_wire.h"

#define STREAM_UART UART_NUM_0
#define STREAM_BAUD CONFIG_RLCSI_UART_BAUD
#define QUEUE_DEPTH 48
#define FRAME_BUF (RLCSI_HEADER_SIZE + RLCSI_LLTF_20_IQ_BYTES + RLCSI_CRC_SIZE)

typedef struct {
    uint8_t data[FRAME_BUF];
    uint16_t len;
} queued_frame_t;

static const char *TAG = "rlcsi_recv";
static const uint8_t SENDER_MAC[6] = RLCSI_SENDER_MAC;
static QueueHandle_t s_queue;
static volatile uint32_t s_sent, s_dropped, s_ignored;

static void wifi_init(void)
{
    ESP_ERROR_CHECK(esp_event_loop_create_default());
    ESP_ERROR_CHECK(esp_netif_init());
    wifi_init_config_t cfg = WIFI_INIT_CONFIG_DEFAULT();
    ESP_ERROR_CHECK(esp_wifi_init(&cfg));
    ESP_ERROR_CHECK(esp_wifi_set_mode(WIFI_MODE_STA));
    ESP_ERROR_CHECK(esp_wifi_set_storage(WIFI_STORAGE_RAM));

#if RLCSI_TARGET_NEW_BAND_API
    ESP_ERROR_CHECK(esp_wifi_start());
    ESP_ERROR_CHECK(esp_wifi_set_band_mode(WIFI_BAND_MODE_2G_ONLY));
    wifi_protocols_t protocols = {.ghz_2g = WIFI_PROTOCOL_11B | WIFI_PROTOCOL_11G | WIFI_PROTOCOL_11N};
    ESP_ERROR_CHECK(esp_wifi_set_protocols(WIFI_IF_STA, &protocols));
    wifi_bandwidths_t bandwidth = {.ghz_2g = WIFI_BW_HT20};
    ESP_ERROR_CHECK(esp_wifi_set_bandwidths(WIFI_IF_STA, &bandwidth));
#else
    ESP_ERROR_CHECK(esp_wifi_set_bandwidth(WIFI_IF_STA, WIFI_BW_HT20));
    ESP_ERROR_CHECK(esp_wifi_start());
#endif

    ESP_ERROR_CHECK(esp_wifi_set_ps(WIFI_PS_NONE));
    ESP_ERROR_CHECK(esp_wifi_set_channel(CONFIG_RLCSI_CHANNEL, WIFI_SECOND_CHAN_NONE));
    /* The receiver keeps its own MAC; it recognises the sender by the sender's MAC instead. */
}

static void esp_now_setup(void)
{
    ESP_ERROR_CHECK(esp_now_init());
    esp_now_peer_info_t peer = {
        .channel = CONFIG_RLCSI_CHANNEL,
        .ifidx = WIFI_IF_STA,
        .encrypt = false,
        .peer_addr = {0xff, 0xff, 0xff, 0xff, 0xff, 0xff},
    };
    ESP_ERROR_CHECK(esp_now_add_peer(&peer));
}

/* Runs in the Wi-Fi task: keep it short, never block. */
static void csi_rx_cb(void *ctx, wifi_csi_info_t *info)
{
    (void)ctx;
    static uint32_t sequence = 0;

    if (info == NULL || info->buf == NULL || memcmp(info->mac, SENDER_MAC, 6) != 0) {
        s_ignored++;
        return;
    }
    /* Only the legacy LLTF block (non-HT, 20 MHz) maps onto the "lltf-20" layout of the contract. */
    if (info->len != RLCSI_LLTF_20_IQ_BYTES) {
        s_ignored++;
        return;
    }
    const wifi_pkt_rx_ctrl_t *rx = &info->rx_ctrl;
    rlcsi_frame_t frame = {
        .sequence = sequence++,
        .device_timestamp_us = (uint64_t)rx->timestamp,
        .channel = (uint8_t)rx->channel,
        .bandwidth_mhz = 20,
        .rssi_dbm = (int8_t)rx->rssi,
        .noise_floor_dbm = (int8_t)rx->noise_floor,
        .layout_id = RLCSI_LAYOUT_LLTF_20,
        .first_word_invalid = info->first_word_invalid ? 1 : 0,
        .iq = (const int8_t *)info->buf,
        .iq_len = RLCSI_LLTF_20_IQ_BYTES,
    };
    memcpy(frame.sender_mac, info->mac, 6);

    queued_frame_t item;
    item.len = (uint16_t)rlcsi_encode(&frame, item.data, sizeof item.data);
    if (item.len == 0 || xQueueSend(s_queue, &item, 0) != pdTRUE) {
        s_dropped++;
    }
}

static void csi_init(void)
{
    ESP_ERROR_CHECK(esp_wifi_set_promiscuous(true));
#if RLCSI_TARGET_NEW_BAND_API
    wifi_csi_config_t csi_config = {
        .enable = true,
        .acquire_csi_legacy = true,
        .acquire_csi_force_lltf = true,
        .acquire_csi_ht20 = false,
        .acquire_csi_ht40 = false,
        .acquire_csi_vht = false,
        .acquire_csi_su = false,
        .acquire_csi_mu = false,
        .acquire_csi_dcm = false,
        .acquire_csi_beamformed = false,
        .acquire_csi_he_stbc_mode = 0,
        .val_scale_cfg = 0,
        .dump_ack_en = false,
        .reserved = false,
    };
#else
    wifi_csi_config_t csi_config = {
        .lltf_en = true,
        .htltf_en = false,
        .stbc_htltf2_en = false,
        .ltf_merge_en = true,
        .channel_filter_en = true,
        .manu_scale = false,
        .shift = false,
    };
#endif
    ESP_ERROR_CHECK(esp_wifi_set_csi_config(&csi_config));
    ESP_ERROR_CHECK(esp_wifi_set_csi_rx_cb(csi_rx_cb, NULL));
    ESP_ERROR_CHECK(esp_wifi_set_csi(true));
}

static void uart_init(void)
{
    const uart_config_t config = {
        .baud_rate = STREAM_BAUD,
        .data_bits = UART_DATA_8_BITS,
        .parity = UART_PARITY_DISABLE,
        .stop_bits = UART_STOP_BITS_1,
        .flow_ctrl = UART_HW_FLOWCTRL_DISABLE,
        .source_clk = UART_SCLK_DEFAULT,
    };
    ESP_ERROR_CHECK(uart_driver_install(STREAM_UART, 4096, 0, 0, NULL, 0));
    ESP_ERROR_CHECK(uart_param_config(STREAM_UART, &config));
}

static void writer_task(void *arg)
{
    (void)arg;
    queued_frame_t item;
    TickType_t last_report = xTaskGetTickCount();
    for (;;) {
        if (xQueueReceive(s_queue, &item, pdMS_TO_TICKS(1000)) == pdTRUE) {
            /* One call per frame: logs from other tasks can never land inside a frame. */
            uart_write_bytes(STREAM_UART, item.data, item.len);
            s_sent++;
        }
        if (xTaskGetTickCount() - last_report >= pdMS_TO_TICKS(10000)) {
            last_report = xTaskGetTickCount();
            ESP_LOGI(TAG, "sent %lu, dropped %lu, ignored %lu", (unsigned long)s_sent,
                     (unsigned long)s_dropped, (unsigned long)s_ignored);
        }
    }
}

void app_main(void)
{
    esp_err_t ret = nvs_flash_init();
    if (ret == ESP_ERR_NVS_NO_FREE_PAGES || ret == ESP_ERR_NVS_NEW_VERSION_FOUND) {
        ESP_ERROR_CHECK(nvs_flash_erase());
        ret = nvs_flash_init();
    }
    ESP_ERROR_CHECK(ret);

    s_queue = xQueueCreate(QUEUE_DEPTH, sizeof(queued_frame_t));
    configASSERT(s_queue != NULL);

    uart_init();
    xTaskCreate(writer_task, "rlcsi_uart", 4096, NULL, 5, NULL);

    wifi_init();
    esp_now_setup();
    csi_init();
    ESP_LOGI(TAG, "receiver up: channel %d, %d baud, expecting sender " MACSTR, CONFIG_RLCSI_CHANNEL,
             STREAM_BAUD, MAC2STR(SENDER_MAC));
}
