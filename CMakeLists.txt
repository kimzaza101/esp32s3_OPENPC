cmake_minimum_required(VERSION 3.16)
# Only the selected Arduino libraries and pinned local USB component are used.
set(ENV{IDF_COMPONENT_MANAGER} "0")
# USB source revisions are checked by tools/bootstrap_secure_build.py before release.
add_compile_definitions(ARDUINO_USB_MODE=0 ARDUINO_USB_CDC_ON_BOOT=0 CORE_DEBUG_LEVEL=0)
include($ENV{IDF_PATH}/tools/cmake/project.cmake)
project(remote_pc_controller VERSION 1.0.0)
