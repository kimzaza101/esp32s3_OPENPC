idf_component_register(
    SRCS "main.cpp" "core.cpp" "credential_store.cpp" "wifi_manager.cpp"
         "wol_manager.cpp" "usb_hid_manager.cpp" "network_manager.cpp" "login_manager.cpp"
    INCLUDE_DIRS "../include"
    REQUIRES framework-arduinoespressif32 nvs_flash bootloader_support efuse
)
