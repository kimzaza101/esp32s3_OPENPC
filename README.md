# ESP32-S3 Remote PC Controller

ระบบ WOL + USB HID + Telegram สำหรับคอมของเจ้าของบัญชี พร้อม Windows Agent ยืนยันสถานะจริงของ physical console และการจำกัดการลองล็อกอิน

**สถานะ: คอมไพล์ได้และทดสอบบอร์ดจริงเรื่องบูต, USB HID enumeration และ LED report แล้ว ยังไม่ทดสอบปลุก S5/พิมพ์ PIN จริง และยังไม่ใช่ระบบล็อกอินอัตโนมัติโดยไม่มีคนตรวจหน้าจอ**

`/wake_login` ส่ง WOL แล้วรอ Windows Agent และ USB จากนั้นออกคำขอยืนยันหน้าจอพร้อม nonce อายุ 90 วินาที ผู้ใช้ต้องเห็นบัญชี/ช่อง PIN ที่ถูกต้องและส่ง `/login <nonce>` จึงเริ่มพิมพ์ ไม่ใช้ ping, USB enumeration หรือ delay เดียวเป็นหลักฐานว่าช่องรหัสพร้อม ระบบนี้ยังไม่มีตัวตรวจ focus บน Secure Desktop; หากมองหน้าจอไม่ได้ ให้ใช้ `/wake` อย่างเดียว หรือ Remote Desktop ผ่าน VPN ที่ตั้งค่าแยกไว้

ข้อมูลที่ยืนยันจากผู้ใช้: ใช้เครื่องนี้, Windows Hello PIN, บอร์ดสกรีน `ESP32S3 2025-V1.4` มี COM และ USB, ต้องการใช้ไฟ USB ของคอมขณะ shutdown อ่าน ROM ผ่าน COM4 ได้ว่าเป็น S3 rev0.2, Flash 16 MB และ embedded PSRAM 8 MB; ไฟ USB ใน S5 และ schematic ผู้ผลิตยังไม่ยืนยัน รายละเอียดอยู่ใน [hardware-verification.md](docs/hardware-verification.md)

## ไฟล์หลัก

| ส่วน | ไฟล์/คู่มือ |
|---|---|
| Firmware | `src/`, `include/`, `platformio.ini` |
| Windows Agent ก่อนล็อกอิน | `windows-agent/agent.py`, Scheduled Task แบบ SYSTEM |
| เตรียมข้อมูลลับ/ใบรับรอง | `tools/prepare.py`, `tools/provision.py` |
| ตัวช่วยตั้งค่าเครื่องนี้/จับคู่บอต | `tools/Start-Setup.ps1`, [telegram-setup.md](docs/telegram-setup.md) |
| โครงสร้างและความหมายสถานะ | [architecture.md](docs/architecture.md) |
| USB / ไฟเลี้ยง | [wiring.md](docs/wiring.md) |
| ติดตั้งและแฟลช | [installation.md](docs/installation.md) |
| BIOS และ Windows | [windows-setup.md](docs/windows-setup.md) |
| ความปลอดภัย/ข้อจำกัด | [security.md](docs/security.md) |
| เตรียม PIN ถาวร / signing / recovery | [permanent-security.md](docs/permanent-security.md) |
| ทดสอบ | [testing.md](docs/testing.md), [validation.md](docs/validation.md) |
| แก้ปัญหา | [troubleshooting.md](docs/troubleshooting.md) |
| เอกสาร API ทางการ | [sources.md](docs/sources.md) |

## คำสั่ง Telegram

ใช้เฉพาะ private chat ที่ Chat ID และ User ID ตรงกับที่ provision ไว้

| คำสั่ง | พฤติกรรม |
|---|---|
| `/start`, `/help` | เมนู |
| `/wake` | Magic Packet 102 bytes สามครั้ง ห่าง 250 ms, cooldown 30 s |
| `/status` | สถานะ Wi-Fi, USB, agent, latch และหลักฐานการปลดล็อก |
| `/login` | ขอ nonce เพื่อยืนยันหน้าจอจริง ยังไม่พิมพ์ PIN |
| `/login <nonce>` | ผู้ใช้ยืนยันช่อง PIN/Password พร้อม แล้วพิมพ์ครั้งเดียว |
| `/wake_login` | WOL แล้วขอการยืนยันหน้าจอเมื่อมีหลักฐานประกอบพร้อม |
| `/cancel` | ยกเลิกงานและการส่งที่ยังค้าง คืนปุ่มที่กดอยู่ ย้อน WOL/ปุ่มที่ส่งแล้วไม่ได้ |

PIN รองรับเลข `0–9` เท่านั้น ใช้ raw keypad HID และต้องได้รับ NumLock LED acknowledgement ก่อนพิมพ์ ไม่ส่ง Enter ต่อท้าย PIN เพื่อเลี่ยงปุ่มหลุดไปยัง Desktop หลัง PIN auto-submit หาก provider ต้องใช้ Enter ให้จบด้วยมือ; ห้ามเปิดโหมดเดาส่ง Enter อัตโนมัติ Password เป็นทางเลือกรองรับ printable US ASCII, US layout ที่ผู้ใช้ตรวจเองและ CapsLock OFF; ไม่รองรับ Unicode

## Build และทดสอบบน Windows

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r tools\requirements.txt
.\.venv\Scripts\pio.exe run -e esp32s3
.\.venv\Scripts\pio.exe run -e lab
.\.venv\Scripts\pio.exe run -e esp32s3-n16r8
.\.venv\Scripts\pio.exe run -e diagnostic-n16r8
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe tools\run_native_tests.py
```

โปรไฟล์ปกติปฏิเสธ vault จนกว่า Flash Encryption เป็น Release mode, Secure Boot เปิด และ encrypted partition พร้อม **การ build สำเร็จไม่ได้เปิดสองอย่างนี้** โปรไฟล์ `secure-release` เตรียมการเซ็น/SDK จาก source และกัน generic upload ไว้ตาม [คู่มือ PIN ถาวร](docs/permanent-security.md); ยังไม่ผ่าน first boot/recovery บนบอร์ดจริง โปรไฟล์ `lab` ใช้เฉพาะข้อมูลทดสอบที่ยอมให้รั่วได้

บอร์ดที่ตรวจพบใช้โปรไฟล์ `esp32s3-n16r8` หรือ `diagnostic-n16r8` ตาม [คู่มือตรวจ USB แบบไม่ส่งปุ่ม](docs/usb-diagnostics.md) โหมดตรวจมี HID + CDC สำหรับอ่านสถานะผ่านสาย USB เส้นเดียว ไม่เปิด Wi-Fi และไม่โหลด/พิมพ์ credential ส่วนการใช้งานจริงใช้ HID-only

Git ใช้ branch `main` และ private repository [kimzaza101/esp32s3_OPENPC](https://github.com/kimzaza101/esp32s3_OPENPC), ไม่ track `.local/`, `.venv/`, `.pio/`, firmware backup หรือไฟล์กุญแจ
