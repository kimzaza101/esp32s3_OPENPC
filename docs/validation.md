# ผลตรวจจริง — 10 พฤศจิกายน 2026

รอบแรกตรวจบนเครื่อง Windows ของผู้ใช้ใน `D:\esp32s3_OPENPC` ตารางแรกเป็น software/local probe ก่อนแฟลช ส่วนผลตรวจบอร์ดจริงหลังผู้ใช้อนุญาตให้ดำเนินการต่ออยู่ในส่วนถัดไป ไม่ได้ shutdown/Sleep/lock Windows, ติดตั้ง SYSTEM task หรือทดลอง credential จริง

| การตรวจ | ผลจริง |
|---|---|
| PlatformIO `esp32s3` reference profile | PASS — espressif32 6.12.0, Arduino 2.0.17, ArduinoJson 6.21.5 |
| PlatformIO `lab` reference profile | PASS — คอมไพล์และ link เป็น ESP32-S3 image ได้ |
| Python unittest | PASS — 9 test methods, มี subcases สำหรับ classification/invalid body |
| Native C++ actual core/controller | PASS — 10 scenarios กับ stub hardware |
| Python compileall | PASS — agent/tools/tests |
| PowerShell parser | PASS — installer, uninstaller, host inspection; ไม่ execute installer |
| WTS local probe บนเครื่องจริง | `session_id=1`, `unlocked_target`, `shell_present=true` |
| TLS ไป Telegram แบบไม่มี bot token | verified chain ผ่าน; ดึง trust anchor ได้ ไม่ใช้ `setInsecure` |
| ตรวจ NIC properties แบบอ่านอย่างเดียว | Magic Packet และ Shutdown WOL Enabled |

Native scenarios: packet/MAC/subnet/credential/clock gates, nonce ผิด, หลักฐานเก่า, session เปลี่ยน, USB generation เปลี่ยน, cancel, เขียน latch ไม่สำเร็จ, reboot พร้อม latch, ตรวจ success สองตัวอย่างใหม่, verification timeout แล้วไม่ retry ใช้ `src/login_manager.cpp` และ `src/core.cpp` เดียวกับ firmware ส่วนฮาร์ดแวร์เป็น stub ไม่ใช้ผลนี้อ้างว่า TinyUSB หรือ PC ทำงานจริง

Python tests ใช้ HTTPS server จริงบน loopback พร้อมใบรับรองชั่วคราว: CA/hostname ผิดต้องถูกปฏิเสธ, key ผิดต้อง401, body/nonceผิดต้อง400, routeผิดต้อง404, echo nonce/target SID ถูกต้อง และ locked state ต้องไม่ทำ `input_ready=true` ไม่เปิด listener บน LAN ระหว่าง tests

ข้อผิดพลาดจากการพัฒนาที่ตรวจพบและแก้แล้ว: ชื่อตัวแปรชน Arduino `pinMode`, macro USB mode ซ้ำกับ board default, ใบรับรองต้องมี SKI/AKI สำหรับ strict verification และลำดับ verify state ที่รีเซ็ตตัวนับ success การทดสอบ native ยืนยันหลังแก้และไม่ใช้ assert crash dialog อีก

ยังไม่ได้ทดสอบ: รุ่นบอร์ดจริง/standby USB/S5/WOL over Wi-Fi bridge, HID enumeration/LED/key delivery, PIN auto-submit, เปลี่ยน layoutบน Secure Desktop, ก่อนล็อกอินจริง, Telegram bot end-to-end, ผลล็อกอิน/Explorerหลัง boot, account lockout, disconnect timing, power failure, encrypted vault readback, secure boot/signing และ production hardening ดู checklist `testing.md` ที่ทุก hardware case เป็น NOT RUN

ไม่มีข้อมูลลับจริงถูก provision หรือ commit

## รอบฮาร์ดแวร์และ GitHub

| การตรวจจริง | ผล |
|---|---|
| GitHub | สร้าง private repo `kimzaza101/esp32s3_OPENPC`, push `main` และตรวจ visibility จริง |
| ROM ผ่าน COM4/CH343 | ESP32-S3 QFN56 rev0.2, Flash16MB quad3.3V, embedded PSRAM8MB, crystal40MHz |
| Security info | Secure Boot disabled / Flash Encryption disabled; ไม่เผาหรือแก้ eFuse |
| สำรอง firmware เดิม | อ่านครบ16,777,216bytes แล้ว `verify_flash` digest ตรงกับบอร์ด; backup+SHA256 manifestเก็บเฉพาะ `.local/backups` |
| Build โปรไฟล์บอร์ดจริง | `esp32s3-n16r8` และ `diagnostic-n16r8` PASS; DIO80MHz, ไม่เปิดPSRAM |
| Diagnostic flash | PASS — bootloader/partition/app hash verifiedโดย esptool, ไม่โหลด credential |
| Boot จริงผ่านUART | ได้ DIAG_STATUS 7ตัวอย่างผ่านCOM4, `key_output=disabled`, HIDยังไม่readyเมื่อสายอยู่COM |
| Native USB จริง | ผู้ใช้ย้ายสายเส้นเดียวไปUSB; Windowsเห็นCompositeDevice + HID Keyboard + CDC COM5 (status OK) |
| Native telemetry | อ่านผ่านCOM5ได้9ตัวอย่าง, `hid_ready=1`, `led_known=1`, `num_lock=1`, `caps_lock=0`, ไม่ส่งปุ่ม |
| Python หลังเพิ่มpairing | PASS — 13 test methods (Agent9 + pairing4) |
| C++ policy regression | PASS — 10 scenarios |
| PowerShell/setup detection | Parser PASS; พบphysical wired adapterที่ใช้ตั้งค่าเพียงหนึ่งตัว |

พบว่า Arduino2.0.17 USBCDC ต้องมีทั้ง DTR/RTS สำหรับ `connected` จึงปรับตัวอ่านเฉพาะnativeCDCให้เปิดทั้งคู่ บนCH343ยังปิดทั้งคู่เพื่อไม่ reset/เข้าbootโดยไม่ตั้งใจ ข้อมูลnative telemetryเก็บใน `.local/hardware/diagnostic-native.json`

ยังไม่ทดสอบการส่ง HID keystroke, Telegram end-to-end (ผู้ใช้ยังไม่ได้สร้างบอตในช่วงตรวจ), Wi-FiบนESP, PIN login, standby USB/S5, WOL wakeจริง, prelogin SYSTEM task, encryption/signing และทุกกรณีpower/USB disconnectขณะส่งรหัส ผลที่ผ่านข้างต้นไม่ถือว่าผ่านรายการเหล่านี้

## แก้การกรอก Token

หลังผู้ใช้พบ invalid-token-format เพิ่มvisible token entryในStart-Setupตามที่ผู้ใช้ขอ, ยังคงซ่อนWi-Fi password/PIN, ตัดspaceหัวท้าย/quoteครอบToken และให้retryTokenโดยเก็บค่าWi-FiในRAMของsetup session ตรวจ Pythonทั้งหมด17 test methodsผ่าน รวมกรณีTokenรูปแบบผิดไม่เรียกnetwork, API401แล้วกรอกใหม่ได้, และhidden defaultเมื่อใช้prepare.pyโดยตรง PowerShell parser/compileallผ่าน ยังไม่อ้างว่าTokenจริงหรือการจับคู่Telegramผ่านจนกว่าผู้ใช้กรอกสำเร็จ

## หลังผู้ใช้สร้าง setup สำเร็จ

ผู้ใช้กรอก wizard สำเร็จและไฟล์ `.local/setup` ครบ ตรวจแบบไม่แสดงข้อมูลลับพบschema/PIN numeric format/paired IDs/agent key/target SID/private CA/server hostnameตรงกัน ACLมีเฉพาะเจ้าของ/SYSTEM/Administrators

แก้CryptographyDeprecationWarningจากการparselegacy public rootซ้ำ โดยเก็บDERของtrust anchorจากverified TLS chainที่ตรวจhostnameแล้ว และตรวจซ้ำว่าDERตรงกับCAในtrusted storeของSSLContextก่อนส่งออกเป็นPEM ไม่ suppress warningและไม่ปิดcertificate validation ทดสอบliveโดยเปลี่ยนCryptographyDeprecationWarningเป็นerrorแล้วผ่าน และCAที่ดึงได้ตรงกับในsetupเดิม จึงไม่ต้องสร้างกุญแจ/กรอกPINใหม่

ผล `tools/verify_setup.py` บนไฟล์จริง:

| การตรวจ | ผลจริง |
|---|---|
| Telegram getMe ผ่านCAที่provision | PASS — bot authenticated, IDตรงtoken ไม่ส่งข้อความ |
| Telegram getWebhookInfo | PASS — ไม่มีwebhookขวางpolling |
| Agent HTTPS บนloopback | PASS — ใบรับรอง/hostname/bearer key/nonce/target SIDถูกต้อง |
| Actual Windows evidence | unlocked_target, Explorer present, input_ready=false |
| Secret isolation | Agent responseไม่มีPIN/password/token/key; reportไม่แสดงข้อมูลลับ |
| Python regression | PASS — 21 test methods รวมtrusted-chain/empty-chain/untrusted-root/TLS rejection |

Preflightเปิดlistenerชั่วคราวเฉพาะ127.0.0.1กับrandom portและปิดเมื่อจบ ไม่ใช่การติดตั้งSYSTEMtask ไม่ทดสอบpreloginหรือPINจริง ไม่เปลี่ยนไฟล์setupเดิม ไม่ provisioncredentialไปESP และไม่แก้eFuse

## เตรียม PIN ถาวร — offline เท่านั้น

ผู้ใช้เลือกเตรียม PIN ถาวรก่อน ตรวจ eFuse ผ่าน COM แบบอ่านอย่างเดียว พบ Secure Boot/Flash Encryption ยังปิด, key blocks0–2 ว่าง อ่าน/เขียนได้, purpose USER, ไม่มี revoke slots0–2 และยังไม่มี Secure Download Mode จากนั้นผู้ใช้ย้ายสายกลับ USB จึงไม่เปิด COM/ลองอัปโหลดอีก

| การตรวจรอบนี้ | ผลจริง |
|---|---|
| SDK/source build | `secure-sdk-check` PASS — Arduino3.3.12 + IDF5.5.5, espressif32 8.0.0, USB sources pin commit |
| Secure Release build | PASS — SDK/bootloader สร้างจาก source, effective config เป็น SBv2 RSA-3072 + Flash Encryption Release + secure ROM download |
| Legacy profile regression | `esp32s3-n16r8` PASS หลังเปลี่ยน runtime guard และแก้ compiler compatibility |
| ขนาด Release app | static RAM52,368bytes/327,680; flash1,057,573bytes/3,145,728 ก่อน padding/signature |
| Key set | RSA3072 สองคู่และ unique32-byte XTS key, ACL ป้องกัน, manifest ผูก MAC/audit hash; อยู่เฉพาะ `.local` |
| Boot/app signatures | bootloader40,960bytes เซ็นสองกุญแจ; appหลัก/สำรองชุดละ1,118,208bytes ตรวจด้วย espsecure และ independent RSA-PSS/key/CRC/digest/Montgomery checker |
| eFuse digest artifacts | SHA256 ของ RSA public-key block ใน signed image ตรงกับไฟล์ digest สำหรับแต่ละกุญแจ |
| Partition layout | ตรวจ exact offsets/size/encrypted flag และ MD5 ของ binary table |
| Vault/ciphertext | vault131,072bytes; encrypt/decrypt round-trip6ส่วนที่ absolute offsets ผ่าน; offsetผิดต้องไม่คืน plaintext เดิม |
| Tamper rejection | เปลี่ยน byte ใน app แล้ว signature check ปฏิเสธ |
| Recovery archive | ZIP CRC, กุญแจและไฟล์ภาพทุกไฟล์ใน archive เทียบกับต้นทางครบ ไม่มี vault plaintext ใน kit |
| Generic upload guard | เรียก `secure-release -t upload` แล้วถูก pre-hook ปฏิเสธก่อน serial access; ไม่แฟลช |
| Regression | Python25 methods PASS; nativeC++10 scenarios PASS; compileall PASS |

ชุดไฟล์พร้อม review อยู่ `.local/security/candidate` ตาม [permanent-security.md](permanent-security.md) การไม่มี external drive ไม่ขวางการเตรียม แต่สำเนานี้ยังอยู่เครื่องเดียว ไม่ถือเป็น independent/offline backup ผล software เหล่านี้ยังไม่พิสูจน์ secure first boot, key/eFuse hardening หลังเปิดจริง, ciphertext vault บนชิป หรือ UART recovery จริง

ระหว่างย้าย SDK พบ FreeRTOS include path, USB/FS selective dependencies, TLS PSK compile gate ของ Arduino และชนิด uint32_t กับ std::min ต่างจาก compiler เก่า จัด config/ชนิดให้ถูกต้องแล้ว Release buildผ่าน ไม่มีการปิด TLS verification นอกจากนี้เคยพบ compiler process crash ใน build-check ระหว่าง parallel build; รันซ้ำด้วย4jobsแล้วผ่าน Release8jobsผ่าน ไม่ใช้ผล build ที่ล้มเป็น artifact

ยังไม่เขียน eFuse, ไม่เขียน PIN/credentials ลงบอร์ด, ไม่ติดตั้ง SYSTEMtask และไม่ทดสอบ PIN/WOL/S5 จริง
