# ESP32-S3 Remote PC Controller

ระบบ WOL + USB HID + Telegram สำหรับคอมของเจ้าของบัญชี พร้อม Windows Agent ยืนยันสถานะจริงของ physical console และการจำกัดการลองล็อกอิน

**สถานะ: คอมไพล์ได้บนโปรไฟล์อ้างอิง แต่ยังไม่ผ่านการทดสอบกับ ESP32/การปลุก S5 จริง และยังไม่ใช่ระบบล็อกอินอัตโนมัติโดยไม่มีคนตรวจหน้าจอ**

`/wake_login` ส่ง WOL แล้วรอ Windows Agent และ USB จากนั้นออกคำขอยืนยันหน้าจอพร้อม nonce อายุ 90 วินาที ผู้ใช้ต้องเห็นบัญชี/ช่อง PIN ที่ถูกต้องและส่ง `/login <nonce>` จึงเริ่มพิมพ์ ไม่ใช้ ping, USB enumeration หรือ delay เดียวเป็นหลักฐานว่าช่องรหัสพร้อม ระบบนี้ยังไม่มีตัวตรวจ focus บน Secure Desktop; หากมองหน้าจอไม่ได้ ให้ใช้ `/wake` อย่างเดียว หรือ Remote Desktop ผ่าน VPN ที่ตั้งค่าแยกไว้

ข้อมูลที่ยืนยันจากผู้ใช้: ใช้เครื่องนี้, Windows Hello PIN, บอร์ดมี COM และ USB, ต้องการใช้ไฟ USB ของคอมขณะ shutdown รุ่นบอร์ดและไฟ USB ใน S5 ยังไม่ยืนยัน รายละเอียดเครื่องที่อ่านจริงอยู่ใน [hardware-verification.md](docs/hardware-verification.md)

## ไฟล์หลัก

| ส่วน | ไฟล์/คู่มือ |
|---|---|
| Firmware | `src/`, `include/`, `platformio.ini` |
| Windows Agent ก่อนล็อกอิน | `windows-agent/agent.py`, Scheduled Task แบบ SYSTEM |
| เตรียมข้อมูลลับ/ใบรับรอง | `tools/prepare.py`, `tools/provision.py` |
| โครงสร้างและความหมายสถานะ | [architecture.md](docs/architecture.md) |
| USB / ไฟเลี้ยง | [wiring.md](docs/wiring.md) |
| ติดตั้งและแฟลช | [installation.md](docs/installation.md) |
| BIOS และ Windows | [windows-setup.md](docs/windows-setup.md) |
| ความปลอดภัย/ข้อจำกัด | [security.md](docs/security.md) |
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
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe tools\run_native_tests.py
```

โปรไฟล์ `esp32s3` ปฏิเสธการอ่าน/เขียน vault หากยังไม่มี Flash Encryption และ Secure Boot จริง **การ build สำเร็จไม่ได้เปิดสองอย่างนี้** ต้องทำกระบวนการ bootloader/signing ตามคู่มือ Espressif และตรวจบอร์ดก่อน โปรไฟล์ `lab` ยอมเก็บข้อมูลใน flash แบบอ่านคืนได้ ใช้เฉพาะข้อมูลทดสอบที่ยอมให้รั่วได้

Git ตั้ง branch `main`, ไม่ track `.local/`, `.venv/`, `.pio/` หรือไฟล์กุญแจ ไม่มี remote ถูกกำหนดและยังไม่ได้เผยแพร่ GitHub
