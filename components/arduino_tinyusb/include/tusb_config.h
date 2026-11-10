#pragma once
// Use Espressif's pinned Arduino USB configuration. The application starts HID device mode only.
#include "../../../.local/deps/arduino-lib-builder-modern/components/arduino_tinyusb/include/tusb_config.h"
#undef CFG_TUSB_OS_INC_PATH
#define CFG_TUSB_OS_INC_PATH freertos/
