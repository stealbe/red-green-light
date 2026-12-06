/*
 * RLGL CSI sender: broadcasts small ESP-NOW packets at a fixed rate so that the receiver can take
 * a CSI measurement from every one of them. It is a plain transmitter: no CSI, no game logic.
 *
 * Based on the official Espressif esp-csi "csi_send" example (Apache-2.0).
 * Frames are legacy 802.11g OFDM at 6 Mbit/s on a 20 MHz channel, so the receiver gets exactly one
 * LLTF block (64 subcarriers, 128 bytes), the "lltf-20" layout of the RLGL CSI contract.
 *
 * STATUS: built in CI (firmware workflow); NOT yet run on hardware.
 */
#include <stdio.h>
#include <string.h>
#include <unistd.h>

#include "esp_event.h"
#include "esp_log.h"
#include "esp_mac.h"
#include "esp_netif.h"
#include "esp_now.h"
#include "esp_wifi.h"
#include "nvs_flash.h"

#include "rlcsi_link.h"

static const char *TAG = "rlcsi_send";
static const uint8_t SENDER_MAC[6] = RLCSI_SENDER_MAC;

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
    ESP_ERROR_CHECK(esp_wifi_set_mac(WIFI_IF_STA, SENDER_MAC));
}

static void esp_now_setup(const esp_now_peer_info_t *peer)
{
    ESP_ERROR_CHECK(esp_now_init());
    ESP_ERROR_CHECK(esp_now_add_peer(peer));
    esp_now_rate_config_t rate = {
        .phymode = WIFI_PHY_MODE_11G,
        .rate = WIFI_PHY_RATE_6M,
        .ersu = false,
        .dcm = false,
    };
    ESP_ERROR_CHECK(esp_now_set_peer_rate_config(peer->peer_addr, &rate));
}

void app_main(void)
{
    esp_err_t ret = nvs_flash_init();
    if (ret == ESP_ERR_NVS_NO_FREE_PAGES || ret == ESP_ERR_NVS_NEW_VERSION_FOUND) {
        ESP_ERROR_CHECK(nvs_flash_erase());
        ret = nvs_flash_init();
    }
    ESP_ERROR_CHECK(ret);

    wifi_init();

    esp_now_peer_info_t peer = {
        .channel = CONFIG_RLCSI_CHANNEL,
        .ifidx = WIFI_IF_STA,
        .encrypt = false,
        .peer_addr = {0xff, 0xff, 0xff, 0xff, 0xff, 0xff},
    };
    esp_now_setup(&peer);

    ESP_LOGI(TAG, "sender up: channel %d, %d packets/s, mac " MACSTR, CONFIG_RLCSI_CHANNEL,
             CONFIG_RLCSI_SEND_HZ, MAC2STR(SENDER_MAC));

    for (uint32_t count = 0;; ++count) {
        esp_err_t err = esp_now_send(peer.peer_addr, (const uint8_t *)&count, sizeof(count));
        if (err != ESP_OK) {
            ESP_LOGW(TAG, "ESP-NOW send failed: %s", esp_err_to_name(err));
        }
        usleep(1000 * 1000 / CONFIG_RLCSI_SEND_HZ);
    }
}
