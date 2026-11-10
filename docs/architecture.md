# โครงสร้างระบบ

```mermaid
flowchart LR
    User[เจ้าของบัญชี / Telegram private chat] -->|HTTPS ตรวจ CA + User ID + Chat ID| ESP[ESP32-S3]
    ESP -->|UDP LAN broadcast / 102-byte Magic Packet| NIC[Ethernet PC]
    ESP <-->|HTTPS private CA + bearer key + nonce| Agent[Windows Agent / SYSTEM startup task]
    Agent --> WTS[WTS physical console / SID / lock state]
    Agent --> Shell[Explorer process in console session]
    User -->|เห็นหน้าจอจริงและยืนยัน nonce| ESP
    ESP -->|USB OTG HID keypad / keyboard| PC[Windows Hello / Credential Provider]
```

Main loop รับผิดชอบ WOL, HID และ state machine; TLS ทั้งหมดอยู่ worker task เดียว มี queue แบบจำกัดขนาดและ snapshot queue ขนาดหนึ่ง รายงานใหม่ทับรายงานเก่า เครือข่ายช้าไม่หยุดจังหวะ HID แต่หลักฐานหมดอายุจะยุติการพิมพ์ HTTP มี connect/read/handshake timeout ไม่อ้างว่าเป็น async ทั้งหมด

| วิธีตรวจ | บอกอะไรได้ | บอกอะไรไม่ได้ |
|---|---|---|
| ICMP ping | IP ตอบ | OS, Login UI, focus, login success |
| TCP port | มี listener | ช่องรหัสพร้อมหรือบัญชีถูกต้อง |
| USB HID ready | host enumerated และ endpoint พร้อม | Windows อยู่หน้าไหน; BIOS ก็ enumerate ได้ |
| Windows Agent | WTS physical console, SID, locked/unlocked, Explorer | field focus และ provider ที่กำลังเลือก |
| Event Log 4624/4800/4801 | เหตุการณ์เมื่อ audit ถูกตั้งค่า; อาจเป็น RDP/network logon | สถานะ UI ปัจจุบันโดยลำพัง |
| Heartbeat | agent มีชีวิต ณ เวลาตัวอย่าง | ช่องรหัสและผลล็อกอินโดยลำพัง |
| Protocol นี้ | TLS identity, challenge echo, boot/session/epoch, อายุหลักฐาน | ไม่เพิ่มความสามารถมอง Secure Desktop |

เลือก Agent + protocol + การยืนยันหน้าจอโดยผู้ใช้เป็น fallback ที่ทำได้จริง ไม่มี custom Credential Provider หรือ Secure Desktop screenshot implementation ในโปรเจกต์ การทำ unattended ต้องออกแบบตัวตรวจ UI/visual feedback ที่เชื่อถือได้เพิ่มและทบทวนความปลอดภัย ไม่ให้เปิดด้วย boolean ว่า “assume ready”

## สถานะ

| สถานะ | หลักฐาน/ความหมาย |
|---|---|
| `PC_OFFLINE` | สำรองไว้สำหรับหลักฐานไฟจากฮาร์ดแวร์; ปัจจุบันไม่ประกาศจาก network timeout |
| `WOL_SENT` | รับคำขอส่ง WOL; ยังไม่ได้ยืนยันว่า PC เปิด |
| `PC_BOOTING` | กำลังรอหลักฐานหลัง WOL; เป็นชื่อขั้นตอน ไม่ใช่ผลตรวจว่าบูตสำเร็จ |
| `WINDOWS_NETWORK_READY` | agent HTTPS ที่เชื่อถือได้ตอบ ไม่เท่ากับ Login UI พร้อม |
| `WINDOWS_LOGIN_SCREEN_READY` | ผู้ใช้ยืนยันหน้าจอจริงด้วย nonce; ข้อความระบุแหล่งหลักฐานว่า USER ATTESTATION |
| `LOGIN_IN_PROGRESS` | เริ่มพิมพ์หลัง persist attempt latch แล้ว |
| `LOGIN_SUCCESS` | เป้าหมาย SID ปลดล็อกบน physical console และมี Explorer; หลังส่งต้องเห็นสอง snapshot ใหม่ |
| `LOGIN_FAILED` | ตรวจพบข้อผิดพลาด HID/preflight ชัดเจน ไม่ใช่การเดาว่ารหัสผิด |
| `UNKNOWN` | ยืนยันไม่ได้ เช่น agent หาย/timeout/ผล auth ไม่ยืนยัน |

Agent ส่ง `input_ready: false` เสมอ ไม่ทำให้ `locked_target` กลายเป็น “พร้อมรับ PIN” ทั้ง two fields นี้มีหน้าที่ต่างกัน `boot_id` เปลี่ยนทุกครั้งที่ agent เริ่มใหม่ `epoch` เปลี่ยนเมื่อ console ID/state เปลี่ยน nonce ผูกการยืนยันกับทั้งสองค่าและ USB generation การเปลี่ยนสถานะที่เกิดระหว่างช่วง polling แล้วกลับเดิมอาจไม่ถูกเห็น จึงต้องไม่อ้างว่าแก้ race ของ UI ได้ทั้งหมด

Timeout: agent evidence <7 s, รอบ boot 180 s, screen confirmation 90 s, typing 35 s, login verification 45 s; ทุกเวลาใช้ monotonic `millis()` แบบรองรับ wraparound การเช็คหลักฐาน/คำสั่ง cancel มาก่อนส่งปุ่มถัดไป PIN ไม่มี Enter; password ส่ง Enter หลังข้อความครบ

## โปรโตคอล Agent

`POST /v1/status` ผ่าน TLS 1.2+ ตรวจ CA และ hostname/IP SAN, `Authorization: Bearer <256-bit key>`, body `{"nonce":"32 lowercase hex characters"}` ไม่มี PIN/Password ใน protocol ตอบ `schema`, `nonce`, `boot_id`, `epoch`, `target_sid`, `session_id`, `session_state`, `shell_present`, `input_ready` ไม่ cache

Firmware ใช้ nonce สุ่มใหม่ทุก request ตรวจ echo และ target SID แล้วประทับเวลารับในเครื่อง ไม่เชื่อ timestamp จาก PC ปิด redirect โดยค่า HTTPClient ปริยาย ไม่มี port-forward, ไม่เปิด UDP listener บน ESP และ Agent รับเฉพาะ endpoint ตรวจสถานะ
