#ifdef REMOTE_PC_DIAGNOSTIC
#include <Arduino.h>
#include <USB.h>
#include <USBHID.h>
#include <USBHIDKeyboard.h>
#include <USBCDC.h>

// Deliberately never call press/write/sendReport: this image cannot type a credential.
static USBHIDKeyboard keyboard;
static USBHID hid;
static USBCDC telemetry;
static portMUX_TYPE reportMux = portMUX_INITIALIZER_UNLOCKED;
static bool ledKnown = false;
static uint8_t ledBits = 0;
static uint32_t ledReports = 0;
static uint32_t sequence = 0;

static void keyboardEvent(void*, esp_event_base_t, int32_t, void* data) {
    const auto* event = static_cast<arduino_usb_hid_keyboard_event_data_t*>(data);
    portENTER_CRITICAL(&reportMux);
    ledKnown = true;
    ledBits = event->leds;
    ++ledReports;
    portEXIT_CRITICAL(&reportMux);
}

void setup() {
    Serial.begin(115200);
    USB.productName("Remote PC HID Diagnostics");
    USB.manufacturerName("Remote PC Controller");
    // Single-source, bus-powered configuration; no remote wake-up capability advertised.
    USB.usbAttributes(0x80);
    keyboard.onEvent(ARDUINO_USB_HID_KEYBOARD_LED_EVENT, keyboardEvent);
    telemetry.begin(115200);
    telemetry.setTxTimeoutMs(10);
    telemetry.enableReboot(false);
    keyboard.begin();
    bool started = USB.begin();
    Serial.printf("DIAG_BOOT schema=1 chip=%s flash_bytes=%u usb_started=%u key_output=disabled\n",
                  ESP.getChipModel(), ESP.getFlashChipSize(), started);
}

void loop() {
    static uint32_t last = 0;
    uint32_t now = millis();
    if (uint32_t(now-last) >= 1000) {
        last = now;
        portENTER_CRITICAL(&reportMux);
        bool known = ledKnown;
        uint8_t bits = ledBits;
        uint32_t reports = ledReports;
        portEXIT_CRITICAL(&reportMux);
        char line[256];
        snprintf(line, sizeof(line), "DIAG_STATUS seq=%u uptime_ms=%u hid_ready=%u led_known=%u num_lock=%u caps_lock=%u led_reports=%u free_heap=%u key_output=disabled\n",
                      ++sequence, now, hid.ready(), known, bool(bits & LED_NUMLOCK),
                      bool(bits & LED_CAPSLOCK), reports, ESP.getFreeHeap());
        Serial.print(line);
        if (telemetry) telemetry.print(line);
    }
    delay(2);
}
#endif
