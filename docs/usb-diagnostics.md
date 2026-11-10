# ตรวจ USB ของบอร์ดจริงโดยไม่ส่งปุ่ม

ใช้ `diagnostic-n16r8` สำหรับบอร์ดสกรีน ESP32S3 2025-V1.4 ที่ตรวจ ROM ได้ Flash16MB/PSRAM8MB โหมดนี้ประกาศเป็น USB composite HID keyboard + CDC serial เพื่ออ่าน telemetry ผ่านสาย native เส้นเดียว แต่ไม่มีการเรียกส่งปุ่ม/ข้อความ, ไม่เปิด Wi-Fi, ไม่อ่าน vault และไม่เก็บ PIN การตรวจนี้ไม่ยืนยันหน้า login หรือ standby S5

## การสำรองก่อนแฟลช

อ่าน Flash เดิมครบ 16 MB และเปรียบเทียบกับอุปกรณ์ด้วย `esptool verify_flash` ก่อนเขียน image ใหม่ ไฟล์สำรองเก็บใน `.local/backups` ที่จำกัด ACL และไม่อัป GitHub เพราะ firmware เดิมอาจมีข้อมูลลับ จด SHA-256/ขนาดใน manifest ที่อยู่ข้างไฟล์ การ restore ต้องใช้ชิป/สถานะ encryption เดิม; ห้ามเผา eFuse ระหว่างนี้

```powershell
.\.venv\Scripts\pio.exe run -e diagnostic-n16r8 -t upload --upload-port COM4
```

ตอนแฟลชใช้สาย COM เส้นเดียว ขณะอ่าน COM ควรเห็น `DIAG_BOOT`/`DIAG_STATUS` และ `key_output=disabled` ค่า `hid_ready=0` เมื่อไม่ได้เสียบ native เป็นผลที่คาดไว้

## สลับเป็น native

1. ปิด serial monitor และถอดสายออกจากพอร์ต COM ของบอร์ดก่อน
2. ใช้สาย data USB **เส้นเดิมเส้นเดียว** ต่อพอร์ตที่สกรีน USB บนบอร์ดเข้าคอม ไม่เพิ่ม adapter/สายCOMอีกเส้น
3. Windows ควร enumerate HID Keyboard และ USB Serial Device ของ Espressif ใน parent device เดียวกัน โหมดนี้ใช้ชื่อ product `Remote PC HID Diagnostics`
4. อ่าน COM ที่เกิดใหม่ที่115200, DTR และ RTS enabled เพื่อรับ CDC telemetry (เงื่อนไขของ USBCDC รุ่น2.0.17) ต้องเห็น `hid_ready=1`; `led_known=1` หมายถึง host ส่ง output LED report มาแล้ว บันทึก num_lock/caps_lock โดยไม่ส่งปุ่มจาก ESP บน CH343 ใช้ DTR/RTS disabled เพื่อไม่รบกวน reset/boot
5. หากยังไม่เห็น HID ให้ตรวจสาย data/พอร์ตจริงก่อน ไม่แก้ด้วยการเปลี่ยน USB Serial/JTAG เป็น HID แบบเดา

USB mode = OTG/TinyUSB (`USB_MODE=0`), CDC on boot ปิด แต่ register `USBCDC` ภายใน diagnostic image อย่างชัดเจนก่อน `USB.begin()` จึงอ่านสถานะ native ได้โดยไม่ต้องต่อสองสาย ตัว firmware ใช้งานจริงไม่มี CDC diagnostic

อ่านและบันทึกเฉพาะ numeric telemetry โดยไม่ส่งปุ่ม:

```powershell
.\.venv\Scripts\python.exe tools\read_usb_diagnostics.py --require-hid --seconds 8 --out .local\hardware\diagnostic-native.json
```

## ข้อจำกัดการอัปเดตเมื่อต่อ USB อย่างเดียว

Diagnostic image ตั้ง `telemetry.enableReboot(false)` จึงไม่รับลำดับ DTR/RTS หรือ 1200-baud touch เพื่อรีบูตเข้า ROM downloader ผ่าน CDC การเห็น COM5/HID และอ่าน telemetry ได้ไม่ได้หมายความว่าอยู่ในโหมดแฟลช ตัวนี้ไม่มี Wi-Fi, OTA หรือ Telegram command สำหรับสั่งอัปเดต

หากไม่มีคนอยู่กับบอร์ด ยังไม่มีเส้นทาง remote update ผ่าน firmware นี้ ให้เก็บ image ที่เตรียมไว้ใน PC ก่อน เมื่อต้องแฟลชจึงใช้ COM/UART ตามขั้นตอนเดิม หรือให้คนเข้า download mode ด้วย BOOT/RESET ผ่าน native USB ตาม [คู่มือ Espressif](https://docs.espressif.com/projects/arduino-esp32/en/latest/tutorials/cdc_dfu_flash.html) และตรวจพอร์ตใหม่ก่อนทำต่อ ข้อจำกัดนี้เป็นของ diagnostic image ปัจจุบัน ไม่ได้หมายความว่า ESP32-S3 ทุกโปรแกรมแฟลชผ่าน native USB ไม่ได้

## คืนโปรแกรมเดิม

ทำเฉพาะเมื่อต้องการย้อนกลับ โดยใช้ COM อย่างเดียวและไฟล์สำรองของบอร์ดนี้:

```powershell
.\.venv\Scripts\python.exe "$env:USERPROFILE\.platformio\packages\tool-esptoolpy\esptool.py" --chip esp32s3 --port COM4 --baud 460800 write_flash 0 .local\backups\esp32s3-before-diagnostics-20261110.bin
```

ยังไม่ใช้โหมด `lab` กับ PIN จริงของผู้ใช้ เพราะ ROM ยืนยันว่าชิปยังไม่มี Flash Encryption/Secure Boot
