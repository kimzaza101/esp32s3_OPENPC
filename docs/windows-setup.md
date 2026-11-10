# BIOS/UEFI และ Windows สำหรับเครื่องนี้

เมนบอร์ดที่อ่านได้ ASRock B760M-HDV/M.2 D4, Windows 11 Pro build 26300, Realtek PCIe GbE Firmware/NIC/BIOS เวอร์ชันจริงอาจทำให้ชื่อเมนูต่างกัน คู่มือ ASRock ตระกูล Intel B760 เป็นคำแนะนำประกอบ ไม่ใช่การตรวจหน้าจอ BIOS ปัจจุบัน

## BIOS

1. จดค่าเดิมและเข้า UEFI ด้วย F2/Del เมื่อสะดวก ไม่มีสคริปต์ reboot ให้เอง
2. Advanced → ACPI Configuration → `PCIE Devices Power On = Enabled` และ LAN Power On ถ้ารุ่น BIOS นี้มี
3. ตรวจ `Deep Sleep` / ErP ว่าไม่ได้ตัด 5V standby ของ NIC/USB ใน S5 หากจำเป็นปิดเฉพาะตัวเลือกนี้ การกินไฟขณะ shutdown จะเพิ่มขึ้น ไม่ต้องปิด Secure Boot, TPM หรือ BitLocker
4. ตรวจตัวเลือก standby USB ของ BIOS จริงและ **วัดพอร์ตที่จะต่อ** อย่าใช้ “USB Keyboard Power On” เป็นหลักฐานว่า USB มีไฟตลอด เพราะตัวเลือก wake กับ supply เป็นคนละเรื่อง
5. BIOS Fast Boot อาจเปลี่ยน timing/USB enumeration ให้ทดสอบ ถ้าจำเป็นค่อยเปลี่ยนพร้อมจดค่าเดิม ไม่ตั้ง blind delays ชดเชย

## Windows NIC และไฟ

ไดรเวอร์ที่อ่านจริงเปิด `Wake on Magic Packet` และ `Shutdown Wake-On-Lan` แล้ว สิ่งนี้ยังไม่ยืนยันว่า NIC ได้ไฟ/armed หลัง S5 ตรวจ Device Manager → Ethernet → Advanced/Power Management และคู่มือ Realtek/OEM หากมี “Allow this device to wake” / “Only allow a magic packet” ให้ตั้งตามความสามารถ driver อย่า disable adapter หรือเปิด WOL ของ Wi-Fi แทน Ethernet

Windows Fast Startup เป็น hybrid shutdown ซึ่งต่างจาก S5 ต้องบันทึกว่าทดสอบสถานะใด หากจะทดสอบ full shutdown ให้บันทึกงานและดำเนินการด้วยตนเอง ทดสอบปิด Fast Startup เฉพาะเมื่อวินิจฉัยว่าเกี่ยวข้อง (เปิดคืนได้) การปิด Fast Startup ไม่รับประกัน S5 wake; Microsoft อธิบายว่า firmware/NIC บางระบบเป็นผู้รองรับ S4/S5 เอง

ESP ต้องต่อ router/AP เดียวกันที่ส่ง UDP directed subnet broadcast ไปถึง Ethernet ได้ สูตรคือ `IP OR NOT subnet_mask`, ไม่ hardcode `.255` หาก network เป็น /23 หรือ subnet อื่น ตั้ง DHCP reservation ให้ PC และ ESP เพื่อ cert/firewall คงที่

## PIN, Password และ Recovery

PIN ในโปรเจกต์หมายถึง Windows Hello **numeric PIN ของเครื่องนี้** ไม่ใช่ Microsoft Account password, BitLocker PIN หรือรหัส BIOS PIN ผูกกับ device และมี TPM anti-hammering; การพิมพ์ผิดครั้งเดียวก็อาจกระทบบัญชีที่มีความพยายามผิดค้างอยู่ ห้ามถือว่า firmware latch ป้องกัน account lockout ได้สมบูรณ์

ก่อนยืนยัน nonce ต้องเห็นบัญชีที่ต้องการ, Sign-in options = PIN, ไม่มี legal notice/บัญชีอื่น/ช่องค้นหา/หน้ากู้คืน และช่อง PIN ว่างพร้อม focus Firmware ไม่กด Tab/Win+Space เดาไปมา ใช้ raw keypad เมื่อ NumLock LED ที่ host รายงานว่า ON จึงลดปัญหา Thai layout แต่ยังต้องทดสอบ provider จริง

กรณี Password: กำหนด `--password-us`, ใช้บัญชีเป้าหมาย SID เดิม, ตรวจ US layout และ CapsLock OFF บนหน้า login จริง อักขระพิเศษ ASCII ผ่าน Arduino keyboard US map; ไม่รองรับ Unicode/Alt-code และไม่สามารถอ่าน layout ของ Secure Desktop จาก agent ได้ บัญชี Microsoft อาจใช้ password ออนไลน์/แคชและ provider ต่างกัน ทดสอบภายใต้ policy ที่ใช้จริง บัญชี Domain อาจต้องเครือข่ายองค์กร/cached logon ห้ามตีความ RDP/network logon เป็น console success

BitLocker pre-boot, Recovery, Safe Mode, credential challenge หลัง PIN ผิด, ต้องกด Ctrl+Alt+Del หรือ PIN unavailable: agent อาจยังไม่ทำงาน หรือ field ที่ต้องการไม่พร้อม ให้คง `UNKNOWN` และแก้ด้วยมือ ไม่ส่ง Windows PIN ไปใส่ BitLocker และไม่แนะนำปิด BitLocker/TPM เพื่อให้ workflow ผ่าน

## วิธีอื่นที่เหมาะกับงาน

| ทางเลือก | เหมาะกับ | ข้อแลกเปลี่ยน |
|---|---|---|
| WOL + HID นี้ | ต้องการปลดล็อก physical console และตรวจหน้าจอได้ | เก็บ PIN บนอุปกรณ์; focus ยังต้องคนยืนยัน |
| Windows Auto Logon | kiosk/เครื่องเฉพาะที่ยอมรับการ login ทุก boot | เปิด physical access และเก็บ credential ใน Windows; ไม่เท่ากับ Hello PIN; ไม่เปิดให้เอง |
| RDP ผ่าน VPN + NLA | ทำงานระยะไกลเมื่อ PC ตื่นแล้ว | ต้อง provision VPN/auth แยก; ไม่รับประกันปลดล็อก physical desktop; Windows 11 Pro รองรับ host |

สำหรับใช้นอกบ้านโดยไม่มีภาพหน้าจอ แนะนำ `/wake` แล้ว RDP ผ่าน VPN ที่ตั้งค่าไว้อย่างถูกต้องมากกว่าการใช้ `/login` ยืนยันโดยเดา โครงการนี้ไม่ได้ติดตั้ง VPN/RDP ให้และไม่เปิดพอร์ตตรงสู่อินเทอร์เน็ต
