# Integration of Espressif's pinned Arduino TinyUSB configuration.
set(USB_ROOT "${PROJECT_DIR}/.local/deps/tinyusb-modern")
set(USB_CONFIG "${PROJECT_DIR}/.local/deps/arduino-lib-builder-modern/components/arduino_tinyusb")
if(NOT EXISTS "${USB_ROOT}/src/tusb.c")
    message(FATAL_ERROR "Run tools/bootstrap_secure_build.py before building secure profiles")
endif()
idf_component_register(
    SRCS "${USB_ROOT}/src/tusb.c" "${USB_ROOT}/src/common/tusb_fifo.c"
         "${USB_ROOT}/src/device/usbd.c"
         "${USB_ROOT}/src/portable/synopsys/dwc2/dcd_dwc2.c"
         "${USB_ROOT}/src/portable/synopsys/dwc2/dwc2_common.c"
         "${USB_ROOT}/src/portable/synopsys/dwc2/hcd_dwc2.c"
         "${USB_ROOT}/src/class/cdc/cdc_device.c"
         "${USB_ROOT}/src/class/hid/hid_device.c"
         "${USB_ROOT}/src/host/usbh.c" "${USB_ROOT}/src/host/hub.c"
         "${USB_ROOT}/src/class/cdc/cdc_host.c" "${USB_ROOT}/src/class/hid/hid_host.c"
         "${USB_ROOT}/src/class/midi/midi_host.c" "${USB_ROOT}/src/class/msc/msc_host.c"
    INCLUDE_DIRS "include" "${USB_ROOT}/src"
    REQUIRES esp_rom freertos soc esp_hw_support esp_timer
)
target_compile_definitions(${COMPONENT_LIB} PUBLIC
    CFG_TUSB_MCU=OPT_MCU_ESP32S3)
target_compile_options(${COMPONENT_LIB} PRIVATE -Wno-type-limits)
