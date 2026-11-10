# ข้อมูลเครื่องและสิ่งที่ยังต้องยืนยัน

ตรวจแบบอ่านอย่างเดียววันที่ 10 พฤศจิกายน 2026 (Asia/Bangkok) ไม่มีการ shutdown, lock, เปลี่ยน BIOS หรือเปลี่ยน network setting

| รายการ | ผลตรวจ |
|---|---|
| เครื่องเป้าหมาย | ผู้ใช้ยืนยันว่าเครื่องนี้ |
| เมนบอร์ด | ASRock B760M-HDV/M.2 D4 |
| OS | Microsoft Windows 11 Pro, 10.0.26300, 64-bit |
| NIC ที่ Up | Realtek PCIe GbE Family Controller #2, interface Ethernet 5 |
| Wake on Magic Packet | Enabled ใน advanced property ของไดรเวอร์ |
| Shutdown Wake-On-Lan | Enabled ใน advanced property ของไดรเวอร์ |
| WOL shutdown link speed | 10 Mbps First |
| Keyboard layouts | English US 00000409, Thai 0000041e |
| Credential | ผู้ใช้แจ้งว่าใช้ PIN; ยังไม่ทราบว่าเป็นตัวเลขล้วนหรือมีอักษร |
| บอร์ด | ผู้ใช้ระบุว่ามี COM กับ USB; ยังไม่ทราบรุ่น/flash size/schematic |
| ไฟ ESP | ผู้ใช้เลือก USB จากคอมขณะ shutdown; ยังไม่วัดใน S5 |
| WTS local probe | session 1, unlocked_target, shell_present=true |

ไม่บันทึก MAC, SID, PIN หรือ bot token จริงในไฟล์ที่ commit ให้ใช้ `tools/inspect-host.ps1` เพื่ออ่านค่าที่ต้องใช้ในเครื่องและกรอกผ่าน provisioning wizard

ยังต้องยืนยันรุ่นบอร์ดก่อนอัปโหลด, ใช้พอร์ต USB ที่ต่อ native GPIO19/20, วัด standby 5V ใน S5, BIOS PCIE wake, LAN/Wi-Fi broadcast domain เดียวกัน, PIN เป็นเลขล้วน, provider auto-submit, NumLock LED report และความพร้อมของ agent ก่อน login จริง ไม่มีผลทดสอบ ESP ต่ออยู่ในเอกสารนี้
