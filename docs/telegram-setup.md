# สร้างและจับคู่บอต

1. เปิด [BotFather](https://t.me/BotFather) ใน Telegram ส่ง `/newbot`, ตั้ง display name และ username ที่ลงท้ายด้วย `bot` ตาม [คู่มือ Telegram](https://core.telegram.org/bots/tutorial)
2. เก็บ Token ไว้ในเครื่อง/Password Manager ไม่ส่งในแชต, GitHub, รูปหน้าจอ หรือ command arguments
3. จาก PowerShell ที่โฟลเดอร์โปรเจกต์ รันตัวช่วย:

```powershell
.\tools\Start-Setup.ps1
```

สคริปต์อ่านเฉพาะwired LAN IP/MAC และWindows SIDของบัญชีปัจจุบันให้เอง ถ้าพบหลายEthernetจะหยุดให้เลือกแบบ explicit ไม่เลือกVPNมาใช้ WOL

Wizard ขอWi-Fi SSID/password และToken โดยตัวช่วยเครื่องนี้แสดง Token ตอนกรอกตามที่ผู้ใช้เลือก ส่วน Wi-Fi password และPINยังซ่อนอยู่ ใช้ `-HideToken` หากต้องการซ่อน Token หรือรัน `prepare.py` ตรง ๆ โดยไม่ใส่ `--visible-token` หากกรอกTokenผิดจะแจ้งให้กรอกเฉพาะTokenใหม่ เก็บค่าWi-FiในRAMของsessionเดิม ไม่ต้องเริ่มใหม่ ยอมรับspaceหัวท้ายและquoteครอบToken แต่ไม่รับusername/ข้อความBotFatherทั้งก้อน

จากนั้นตรวจ `getMe`/TLS และหากบอตมีwebhookใช้อยู่จะให้แก้ก่อนลองใหม่ แล้วแสดง `/pair <nonce>` ที่สุ่ม128-bit ให้ส่งใน **private chatกับบอตของตน** ภายใน3นาที ผู้ใช้ต้องกดStartที่บอตด้วย ระบบรับเฉพาะข้อความตรงกับnonce, ไม่เก่ากว่า60s, จากคนจริงในprivate chatที่chatIDตรงsenderID แล้วหาChat ID/User IDให้อัตโนมัติ ไม่ต้องหาค่าจากURLที่มีToken

เมื่อจับคู่แล้ว wizard ขอPINตัวเลขแบบซ่อน/ยืนยันซ้ำ และสร้างไฟล์localที่จำกัดACLใน`.local/setup` ไม่มีการส่งPINไปTelegram ไม่มีการflash/provisionหรือinstallSYSTEMtaskจากตัวช่วยนี้

ตรวจToken/ใบรับรองและAgentกับWindowsจริงโดยไม่พิมพ์PIN:

```powershell
.\.venv\Scripts\python.exe tools\verify_setup.py
```

ตัวตรวจใช้Telegram APIแบบอ่านอย่างเดียวและเปิดAgentเฉพาะloopbackชั่วคราว รายงานเฉพาะผลตรวจ/สถานะ ไม่แสดงข้อมูลลับ ข้อความ `Prepared protected files` หมายถึงสร้างsetupสำเร็จ หากพบคำเตือนlegacy CAจากprepareรุ่นเดิม ไฟล์เดิมยังใช้ต่อได้ รุ่นแก้ไขส่งออกCAจากverified TLS chain/trusted storeโดยไม่parselegacy rootซ้ำ ไม่ต้องรันwizardทับไฟล์เดิม

บนบอร์ดที่ตรวจพบ Secure Boot/Flash Encryptionยังปิด จึงคงdiagnosticimageที่ไม่พิมพ์ปุ่มไว้ก่อน ห้ามprovisionPINจริงด้วย`lab` การเตรียมไฟล์บนPCไม่เท่ากับเปิดใช้credentialsบนESP

หากเคยสร้างsetupแล้ว ต้องใช้โฟลเดอร์ใหม่เพื่อไม่ทับข้อมูลเดิม:

```powershell
.\.venv\Scripts\python.exe tools\prepare.py --host <PC_RESERVED_IP> --mac <WIRED_MAC> --target-sid <SID> --pair-telegram --out .local\setup-new
```
