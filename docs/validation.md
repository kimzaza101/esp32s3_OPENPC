# ผลตรวจจริง — 10 พฤศจิกายน 2026

รอบนี้ตรวจบนเครื่อง Windows ของผู้ใช้ใน `D:\esp32s3_OPENPC` ผลด้านล่างเป็น software/local probe เท่านั้น ไม่มีการแฟลช ESP, shutdown/Sleep/lock Windows, ติดตั้ง SYSTEM task หรือทดลอง credential จริง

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

ไม่มีข้อมูลลับจริงถูก provision หรือ commit ไม่มี remote Git/GitHub ถูกตั้งขึ้นในรอบนี้
