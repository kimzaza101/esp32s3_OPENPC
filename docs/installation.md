# ติดตั้ง

## 1. ตรวจข้อจำกัดก่อน

อ่าน `wiring.md`, `security.md` และ `windows-setup.md` ก่อน โปรไฟล์เริ่มต้นเป็น DevKitC-1-N8 อ้างอิง; บอร์ดที่ตรวจจริง16MBใช้ `esp32s3-n16r8`/`diagnostic-n16r8` หรือ secure profiles ตาม [permanent-security.md](permanent-security.md) ไม่มี PSRAM dependency ไม่ต้องเปิดเคสหรือแตะขาเมนบอร์ด

สร้าง venv และติดตั้ง `tools/requirements.txt` ตาม README ใช้ Python 3.13+ สำหรับ wizard ดึง verified Telegram CA; Agent ใช้ Python 3.11+ ที่ติดตั้ง system-wide ใน Program Files และผู้ใช้ทั่วไปแก้ interpreter/library ไม่ได้

## 2. เตรียม LAN และ Telegram

PC ต่อ Ethernet, ESP ต่อ Wi-Fi 2.4 GHz บน LAN/VLAN เดียวกัน ปิด AP/client isolation เฉพาะเครือข่ายบ้านที่ต้องให้สื่อสารกัน Router ต้อง bridge Wi-Fi → Ethernet broadcast จอง DHCP ของ PC และ ESP ไม่ใช้ port forwarding WOL/Agent/RDP

สำหรับเครื่องนี้มีตัวช่วย `tools/Start-Setup.ps1` อ่านhost/MAC/SIDและจับคู่บอตด้วยnonceให้เอง ดู [telegram-setup.md](telegram-setup.md) หากใช้วิธีนี้ไม่ต้องคัดลอกChat ID/User IDด้วยตนเอง

สร้างบอตผ่าน BotFather, เก็บ token ใน password manager, เปิด private chat กับบอต ใช้ Telegram `getUpdates` จากเครื่องที่เชื่อถือได้เพื่อหาตัวเลข `message.chat.id` และ `message.from.id` ตรวจทั้งคู่ ไม่ใช้ username แทน ID และไม่โพสต์ token ใน terminal command/history/ภาพหน้าจอ ถ้าเคยตั้ง webhook ต้องเอาออกอย่างตั้งใจ (polling ใช้พร้อม webhook ไม่ได้) เฟิร์มแวร์ไม่ลบ webhook ให้เอง

อ่าน MAC ของ Ethernet และ SID ของบัญชีที่จะปลดล็อก:

```powershell
.\tools\inspect-host.ps1
[Security.Principal.WindowsIdentity]::GetCurrent().User.Value
```

## 3. สร้างกุญแจและ provisioning

```powershell
.\.venv\Scripts\python.exe tools\prepare.py --host <PC_LAN_IP> --target-sid <WINDOWS_SID> --mac <ETHERNET_MAC_WITH_COLONS>
```

Wizard ขอ Wi-Fi, token และ PIN แบบไม่ echo รหัส ไม่ส่ง PIN ออกเครือข่าย ดึง Telegram trust anchor จาก chain ที่ TLS ตรวจผ่านแล้วเท่านั้น ใช้ `--telegram-ca` หากจะให้ public root CA ที่ตรวจจากแหล่งทางการเอง ไฟล์ทั้งหมดอยู่ `.local/setup` ที่ตั้ง ACL สำหรับเจ้าของ, SYSTEM และ Administrators ก่อนเขียนข้อมูลลับ ไม่มี hardcoded credentials ใน build

ได้ `device.json` (รวม PIN, อยู่แค่เครื่อง provision), `agent.json` (ไม่มี PIN), `ca.pem`, `ca.key`, `server.pem`, `server.key` อย่าคัดลอก `device.json` หรือ `ca.key` ไปไว้ในโฟลเดอร์ agent ถ้าต้องเปลี่ยน credential ให้สร้างโฟลเดอร์ `--out .local/rotation-วันที่` ใหม่แล้ว provision ใหม่แบบ local

## 4. ติดตั้ง Agent ก่อนล็อกอิน

ยังไม่ติดตั้งให้อัตโนมัติในงานพัฒนานี้ Installer ต้องเปิด PowerShell แบบ Administrator และใช้ interpreter ใน Program Files ที่เชื่อถือได้ (Python ใน `.venv` ของ workspace ไม่ผ่านนโยบายนี้):

```powershell
.\windows-agent\Install-Agent.ps1 -PythonExe 'C:\Program Files\Python313\python.exe' -ConfigFile '.\.local\setup\agent.json' -EspAddress '<ESP_RESERVED_IPV4>'
```

ติดตั้งสคริปต์/cert/key/config ใน `%ProgramData%\EspRemotePc` ที่ SYSTEM/Administrators เท่านั้นแก้ได้ จดทะเบียน Scheduled Task `EspRemotePcAgent` แบบ **AtStartup + SYSTEM + ServiceAccount**, ไม่ต้องมี interactive logon และ restart เมื่อ process ล้ม เพิ่ม firewall เฉพาะ TCP 8443 จาก ESP IPv4 บน Private profile ไม่ได้จดทะเบียนเป็น SCM Windows Service และไม่ใช้ checkbox “run only when user logged on”

ตรวจ Task Scheduler Last Run Result, PID/listener, และ HTTPS ด้วย CA ก่อน shutdown อย่าเปลี่ยน network เป็น Private บนเครือข่ายสาธารณะ ถ้า path Python จริงต่างจากตัวอย่างให้ใส่ path จริง ต้องทดสอบ cold boot ก่อนล็อกอินแยกต่างหาก `Uninstall-Agent.ps1` เอา task/firewall ออกแต่เก็บไฟล์ไว้ตรวจเอง

อ่านหลักฐานอย่างเดียวใน session ปัจจุบันโดยไม่ติดตั้ง:

```powershell
$targetSid = [Security.Principal.WindowsIdentity]::GetCurrent().User.Value
.\.venv\Scripts\python.exe windows-agent\agent.py --probe $targetSid
```

## 5. Build / Flash / Provision

`esp32s3` build ปกติไม่ได้เปิด flash encryption หรือ secure boot ใน Arduino bootloader ที่มากับแพ็กเกจ ต้องมี hardened bootloader, eFuses, signing key และ signed app ที่ตรวจสอบครบก่อนใช้งานข้อมูลจริง ดู `security.md` ห้ามลองเผา eFuse ตามคำสั่งทั่วไปบนบอร์ดที่ยังไม่ทราบรุ่น

สำหรับ PIN จริงที่เตรียมไว้ ให้ใช้เส้นทาง secure-release และชุดกู้คืนตาม [permanent-security.md](permanent-security.md) ซึ่งแยก build/offline verification ออกจาก activation ถาวร ห้ามนำ `.local/setup/device.json` จริงไปใช้กับตัวอย่าง lab ด้านล่าง

ถ้าทดสอบด้วย credential ชั่วคราวที่ยอมให้รั่วได้ ให้ opt-in `lab` แล้วใช้ COM อย่างเดียว ถอด native USB ก่อน:

```powershell
.\.venv\Scripts\pio.exe run -e lab -t upload --upload-port COMx
.\.venv\Scripts\python.exe tools\provision.py --port COMx --file .local\setup\device.json
```

หลังเปิด provision tool กด RESET บอร์ดเพื่อเปิด window 30 s รอ `Local provisioning succeeded` จากนั้น reset ปิด tool และถอด COM เมื่อเริ่มใช้งานให้ต่อ native USB เส้นเดียวจาก PC ตามผังที่ตรวจรุ่นบอร์ดแล้ว ถ้าใช้ production provisioning กับชิปที่ยังไม่ hardened จะได้รับ `ERROR_VAULT_REQUIRES_FLASH_ENCRYPTION_AND_SECURE_BOOT` ไม่ใช่ข้อผิดพลาดที่ควรแก้ด้วยการปิดตรวจสอบ

## 6. ทดสอบตามลำดับ

เริ่ม `/status` บนเครื่องที่เปิดและปลดล็อกอยู่ (ต้องไม่พิมพ์อะไร), `/wake` บนเครื่องที่เปิดอยู่, Sleep, แล้ว S5 โดยมีคนตรวจเครื่อง ล็อกอินทดสอบด้วยบัญชีทดสอบก่อน หาก PIN provider ไม่ auto-submit หรือไม่ส่ง LED report ให้หยุดและบันทึกข้อจำกัด ไม่ลองส่งปุ่มเดาสุ่ม

หลังลองรหัสแล้วผลไม่ยืนยัน latch จะค้างข้าม reboot ตรวจหน้าจอ/สถานะบัญชีด้วยตัวเองก่อน reset ผ่าน UART (ถอด native ใช้ COM อย่างเดียว):

```powershell
.\.venv\Scripts\python.exe tools\provision.py --port COMx --reset-attempt
```

ไม่เก็บรหัสใน Telegram และไม่เอารหัสใส่อาร์กิวเมนต์ CLI, ไม่มี remote reset latch หรือ remote credential provisioning
