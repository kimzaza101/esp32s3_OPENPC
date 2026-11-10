# แหล่งอ้างอิงทางการ

ตรวจวันที่ 10 พฤศจิกายน 2026; ใช้ source รุ่นที่ build จริงประกอบกับเอกสารปัจจุบัน เวอร์ชันใหม่กว่าจะใช้ API ต่างกันได้

- [Arduino ESP32 2.0.17 USBHIDKeyboard header](https://github.com/espressif/arduino-esp32/blob/2.0.17/libraries/USB/src/USBHIDKeyboard.h): `press`, `pressRaw`, `releaseAll`, output LED event
- [Arduino ESP32 2.0.17 USBHID header](https://github.com/espressif/arduino-esp32/blob/2.0.17/libraries/USB/src/USBHID.h): `ready`, `SendReport`; ตรวจซ้ำกับ header ที่ PlatformIO ติดตั้งและ build จริง
- [Espressif USB device stack / ESP32-S3](https://docs.espressif.com/projects/esp-idf/en/latest/esp32s3/api-reference/peripherals/usb_device.html): GPIO19/20, shared PHY, self-powered VBUS sense
- [Espressif Flash Encryption](https://docs.espressif.com/projects/esp-idf/en/stable/esp32s3/security/flash-encryption.html): encrypted partitions, release mode, irreversible eFuse implications
- [Espressif Secure Boot V2](https://docs.espressif.com/projects/esp-idf/en/stable/esp32s3/security/secure-boot-v2.html): signed bootloader/app และ key policy; ต้องเลือกเอกสารให้ตรง SDK ที่ใช้ทำ production จริง
- [Telegram Bot API](https://core.telegram.org/bots/api): HTTPS, getUpdates offset/allowed_updates, webhook incompatibility, sendMessage
- [Telegram Bots FAQ](https://core.telegram.org/bots/faq): polling acknowledgement และ duplicate updates
- [Microsoft WTSINFOEXW](https://learn.microsoft.com/en-us/windows/win32/api/wtsapi32/ns-wtsapi32-wtsinfoexw): extended session information
- [Microsoft WTSINFOEX_LEVEL1_W](https://learn.microsoft.com/en-us/windows/win32/api/wtsapi32/ns-wtsapi32-wtsinfoex_level1_w): SessionFlags LOCK=0 / UNLOCK=1; รองรับ Windows10/11 ไม่ใช้ reversed Win7 flags
- [Microsoft Interactive Services](https://learn.microsoft.com/en-us/windows/win32/services/interactive-services): Session0 isolation และห้ามอ้างว่า serviceมอง fieldบน secure desktopได้โดยตรง
- [Microsoft Credential Providers](https://learn.microsoft.com/en-us/windows/win32/secauthn/credential-providers-in-windows): พื้นที่ extensibility ของการล็อกอิน; โครงการนี้ไม่ได้ติดตั้ง custom provider
- [Microsoft WOL behavior](https://learn.microsoft.com/en-us/troubleshoot/windows-client/setup-upgrade-and-drivers/wake-on-lan-feature): S3/hibernate/hybrid shutdown และ firmware-dependent S5
- [Microsoft Windows Hello FAQ](https://learn.microsoft.com/en-us/windows/security/identity-protection/hello-for-business/faq): device-bound PIN และ anti-hammering
- [ASRock B760M-HDV/M.2 D4](https://asrock.com/MB/Intel/B760M-HDVM.2%20D4/index.us.asp): ข้อมูลรุ่นเมนบอร์ด
- [ASRock Intel B760 BIOS guide](https://download.asrock.com/Manual/Software/Intel%20B760/Software_BIOS%20Setup%20Guide_English.pdf): Chipset Deep Sleep, ACPI PCIE Devices Power On; ตัวเลือกขึ้นกับรุ่น/BIOS
- [Python SSL](https://docs.python.org/3/library/ssl.html): `get_verified_chain`, `get_ca_certs(binary_form=True)`, DER/PEM conversion; ส่งออกtrust anchorที่TLSตรวจและมีในtrusted store
- [PyCA legacy CA serial warning](https://github.com/pyca/cryptography/issues/13287): บางpublic CAมีnon-positive serial จึงเตือนเมื่อparseซ้ำ ไม่ใช่ข้อผิดพลาดจากการสร้างprivate CAของโปรเจกต์
