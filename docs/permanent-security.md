# เตรียมเก็บ PIN ถาวรบน ESP32-S3

ขอบเขตรอบนี้คือ **เตรียมและตรวจไฟล์ใน PC** ไม่เปิดความปลอดภัยบนบอร์ด การบูตครั้งแรกของ bootloader ที่เปิด Secure Boot/Flash Encryption สามารถเขียน eFuse ถาวรได้ จึงห้ามนำไฟล์ชุดนี้ไปลองแฟลชด้วยคำสั่งทั่วไป

## ชุดที่เลือก

- ESP32-S3 rev0.2, Flash16MB, DIO80MHz, ไม่ใช้ PSRAM
- PlatformIO espressif32 8.0.0, Arduino 3.3.12 เป็น ESP-IDF component, ESP-IDF 5.5.5 สร้าง bootloader/SDK จาก source
- Secure Boot V2, RSA-3072, กุญแจหลักและกุญแจสำรองคนละคู่; bootloader เซ็นทั้งสองคู่, app0 เซ็นหลัก, app1 เซ็นสำรอง
- Flash Encryption **Release mode**, AES-XTS-128 ใช้ key material 256-bit ที่สุ่มเฉพาะบอร์ด เก็บสำเนา host key ไว้สำหรับสร้าง ciphertext เมื่อต้องกู้คืนผ่าน UART
- ROM download ใช้ Secure Download Mode เพื่อคงทางกู้คืนผ่าน COM/UART ไม่ปิด ROM download ทั้งหมด ไม่เปิด insecure download/JTAG หรือ aggressive key revoke
- Native USB ของ application ใช้ HID device เท่านั้น การมี USB host/CDC code ในไลบรารีไม่ได้เริ่ม interface เหล่านั้นใน application

Arduino 2.0.17/IDF4.4 ของโปรไฟล์เดิมเก็บไว้สำหรับ reference/diagnostic เท่านั้น IDF4.4 หมดการสนับสนุนแล้ว จึงไม่ใช้เป็นฐานสำหรับการเปิดความปลอดภัยถาวรครั้งนี้

## พาร์ทิชันและตำแหน่ง

| ส่วน | Offset | ขนาดพื้นที่ |
|---|---|---|
| Bootloader พร้อมสองลายเซ็น | `0x0` | ถึงก่อน `0x10000` |
| Partition table | `0x10000` | `0x1000` |
| NVS: offset/latch; ไม่มี PIN/token | `0x11000` | `0x6000` |
| OTA data | `0x17000` | `0x2000` |
| app0 หลัก | `0x20000` | `0x300000` |
| app1 สำรอง | `0x320000` | `0x300000` |
| vault, flag encrypted | `0x620000` | `0x20000` |

app1 เป็นสำเนา application ที่เซ็นด้วยอีกกุญแจสำหรับ boot fallback ไม่ใช่หลักฐานว่าทดสอบ recovery บนฮาร์ดแวร์แล้ว Firmware ปฏิเสธ vault จนกว่า runtime จะรายงาน Flash Encryption Release mode, eFuse Secure Boot เปิด และ partition มี encrypted flag ครบ

## สิ่งที่เก็บเฉพาะในเครื่อง

ทุกไฟล์ด้านล่างอยู่ใน `.local/` ซึ่ง Git ignore และจำกัด ACL ให้เจ้าของ/SYSTEM/Administrators:

- `security/device-audit.json`: eFuse snapshot แบบอ่านอย่างเดียวก่อนเตรียม
- `security/keys/`: private/public signing keys สองคู่, flash key, manifest ผูก MAC และ hash ของ audit
- `security/candidate/`: signed images, ciphertext ที่ผูกกับ offset, public-key digests, manifest และ `PRIVATE-recovery-kit.zip`
- `setup/device.json`: ข้อมูลตั้งค่า/PIN จริงจาก wizard; ไม่คัดลอกไป Windows Agent
- `backups/`: full-flash backup ก่อน diagnostic ที่เทียบ digest กับบอร์ดแล้ว

ZIP กู้คืนมี **private keys** และ ciphertext ของ vault ภายใน ZIP ไม่มี password encryption; อาศัย ACL ของโฟลเดอร์ จึงต้องรักษาเหมือนกุญแจเข้าเครื่อง ห้าม commit/แนบแชต/อัปโหลด GitHub หรือวางในโฟลเดอร์สาธารณะ หากคัดลอกออกไปต้องจัดการสิทธิ์และการเข้ารหัสปลายทางด้วย

ผู้ใช้ยังไม่มีไดรฟ์หรือ USB สำหรับสำรองต่างหาก ดังนั้นชุดในเครื่องนี้ **ยังไม่ใช่สำเนาอิสระ** หากดิสก์เสียพร้อมกันจะสูญเสียกุญแจและทางอัปเดต/กู้คืนที่พึ่งกุญแจเหล่านี้ การเตรียมไฟล์ดำเนินต่อได้; ก่อน activation ต้องทบทวนและยอมรับข้อจำกัดนี้อย่างชัดเจน หรือจัดสำเนาที่ปลอดภัยอีกที่ก่อน

## สร้างซ้ำโดยไม่แตะบอร์ด

ต้องมี Python3.10 สำหรับ build SDK และ Python3.13+ สำหรับ setup/tools (รอบนี้ใช้3.14) พร้อม Git และ dependencies จาก `tools/requirements.txt` ก่อนรันขั้นนี้ต้องมี audit ของบอร์ดเป้าหมายและ key set ที่ตรวจแล้ว

```powershell
# ครั้งแรกเท่านั้น: หลังเก็บ read-only audit แล้ว สคริปต์ไม่เขียนทับ key set ที่มีอยู่
.\.venv\Scripts\python.exe tools\prepare_security_keys.py

# ดึง USB sources ตาม commit ที่ล็อกไว้; ไม่ checkout ทับไฟล์ที่เปลี่ยน
.\.venv\Scripts\python.exe tools\bootstrap_secure_build.py
.\.venv-idf\Scripts\pio.exe run -e secure-sdk-check
.\.venv-idf\Scripts\pio.exe run -e secure-release

# ต้องใช้ชื่อโฟลเดอร์ใหม่หากเคยสร้าง candidate แล้ว
.\.venv\Scripts\python.exe tools\prepare_security_bundle.py
```

`prepare_security_bundle.py` ไม่มี serial API หรือคำสั่ง esptool/espefuse สำหรับเขียนบอร์ด มันตรวจ audit/key binding, effective sdkconfig, partition table+MD5, ลายเซ็นด้วย espsecure และตัวตรวจ RSA อิสระ, tampered-image rejection, encrypt/decrypt round-trip ที่ offset จริง, wrong-offset rejection และเนื้อหา/CRC ของ ZIP กู้คืน

vault plaintext ที่สร้างระหว่างเข้ารหัสอยู่ใน temporary directory ที่ ACL ป้องกันและลบเมื่อจบ ไม่อ้างว่าเป็น secure erase บน SSD; setup เดิมยังมี PIN เพื่อ provision ภายหลัง มี ciphertext ครบทั้ง partition ใน `vault-encrypted.bin` ไม่พิมพ์ PIN/token/key ลง log หรือ Telegram

`secure-*` ทั้งสองโปรไฟล์ปิด generic `upload`, `erase` และ target ที่เขียน hardware ตั้งแต่ pre-hook พร้อม deny-upload สำรอง การ compile สำเร็จจึงไม่ส่งผลต่อ eFuse หรือ Flash ของบอร์ด ข้อป้องกันนี้ไม่ครอบคลุมการเรียก esptool เองนอก PlatformIO

## ลำดับ activation ที่ต้องตรวจอีกครั้งก่อนทำจริง

ส่วนนี้เป็นแผนสำหรับ review **ยังไม่ใช่สคริปต์ activation ที่รันผ่านแล้ว** ต้องมีการอนุมัติเขียนถาวรก่อนเริ่ม และใช้ COM/UART กับไฟเลี้ยงคงที่ เมื่อผู้ใช้ย้ายสายไป USB ให้เตรียมใน PC ต่อได้โดยไม่ลองเขียน UART

1. ตรวจ MAC/flash/eFuse สดอีกครั้ง ให้ตรงกับ audit/key set และตรวจ hash ไฟล์ทั้งชุด สำรอง flash เดิมก่อน erase และยืนยันทางกู้คืน/ข้อจำกัดสำรองในเครื่องเดียว
2. เมื่ออนุมัติแล้ว เตรียม flash ที่ว่าง ไม่ให้มี secret/firmware เดิมตกค้าง เขียน unique XTS key ลง BLOCK_KEY0 พร้อม read/write protection **ก่อน** เปิด Secure Boot
3. เขียน primary/recovery public-key digests ลง BLOCK_KEY1/2 เป็น SECURE_BOOT_DIGEST0/1 ตามลำดับ ให้ write-protected แต่ **ต้องอ่านได้** ห้าม read-protect Secure Boot digest blocks ตรวจว่าสอง key slots นี้ไม่ถูก revoke
4. จัดวาง bootloader สองลายเซ็น, partition table ธรรมดา, app0/app1 ที่เซ็นแล้ว และ OTA data ว่างให้ครบโดยไม่ปล่อย reset กลางชุด **ยังไม่ใส่ PIN/vault** ตรวจ offsets จาก manifest แทนการใช้ PIO upload list ซึ่งมีไฟล์ partition-table signature ที่ไม่ได้เลือกใช้ในชุดนี้
5. อนุญาต first boot โดยจ่ายไฟคงที่ Bootloader เข้ารหัสในที่เดิมด้วย XTS key ที่ pre-burn ไว้ แล้วตั้ง Release/Secure Boot/download/JTAG policy ตาม SDK ขั้นนี้ย้อน eFuse กลับไม่ได้
6. อ่าน security info และ UART `SECURITY_STATUS secure_boot=1 flash_release=1 encrypted_vault=1` ตรวจ hardening/revoke/read-protection จริงให้ตรงแผนก่อนนำ PIN เข้า Flash
7. หลังข้อ6ผ่านเท่านั้น จึงเขียน `vault-encrypted.bin` ที่ offset `0x620000` ด้วย secure UART/no stub/no compression และตรวจการโหลด vault สำเร็จ **ห้ามเขียน ciphertext vault ก่อน first-boot encryption เพราะจะเข้ารหัสซ้ำ** หรือ provision plaintext ผ่าน local UART ของ application หลัง runtime guard ผ่าน
8. ทดสอบ USB HID enumeration/LED, Wi-Fi/Telegram และการทำงานหลัง reboot จากนั้นติดตั้ง/ตรวจ Windows Agent ก่อนทดสอบการพิมพ์ PIN จริงครั้งเดียวโดยผู้ใช้ดูหน้าจอ

เมื่อเปิดแล้ว การกู้คืนใช้ **signed + pre-encrypted images** ที่ offset เดิมผ่าน secure UART ไม่ใช้ unsigned firmware, PIO upload ทั่วไป หรือ full-flash plaintext backup เดิม กุญแจ signing สำรองเพิ่มทางเลือกอัปเดต แต่ไม่แก้ปัญหา flash key สูญหายหรือ eFuse เสียหาย

ยังไม่มีการทดสอบไฟดับระหว่าง encryption, UART recovery หลังเปิดจริง, Secure Boot บูตจริง, encrypted vault บนชิป, PIN login หรือ S5/WOL ผล offline ใช้อ้างแทนผล hardware เหล่านี้ไม่ได้

อ้างอิง: [Flash Encryption IDF5.5.5](https://docs.espressif.com/projects/esp-idf/en/v5.5.5/esp32s3/security/flash-encryption.html), [Secure Boot V2 IDF5.5.5](https://docs.espressif.com/projects/esp-idf/en/v5.5.5/esp32s3/security/secure-boot-v2.html), [Arduino as IDF component/USB](https://docs.espressif.com/projects/arduino-esp32/en/latest/esp-idf_component.html), [IDF4.4 EOL advisory](https://documentation.espressif.com/AR2024-008%20End-of-Life%20Advisory%20for%20ESP-IDF%20v4.4%20Release%20Branch%20EN.pdf).
