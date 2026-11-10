# แก้ปัญหา

| อาการ | ตรวจ/แนวทาง |
|---|---|
| บอร์ดดับเมื่อ shutdown | วัด VBUS พอร์ตจริง ตรวจ Deep Sleep/ErP/standby USB; ถ้าไม่มีไฟ S5 ใช้แนวทางไฟเดียวนี้ไม่ได้ ห้ามเสียบ adapter เพิ่มโดยไม่ดู schematic |
| Native USB ไม่เป็น keyboard | ตรวจรุ่น S3, native port ไม่ใช่ COM, data cable, `USB_MODE=0`, CDC off; COM bridge จะไม่กลายเป็น HID |
| WOL sent แต่เครื่องไม่ตื่น | Ethernet MAC, NIC standby, BIOS PCIE wake, S5 capability, AP isolation/VLAN broadcast; packet sent ไม่ยืนยัน power on |
| Agent unavailable | task/Python absolute path/ACL/Windows Private profile/ESP IP reservation, HTTPS cert SAN/CA/expiry, TCP8443; ไม่ใช้ ping เป็นหลักฐาน UI |
| Agent ตอบก่อน login ไม่ได้ | ติดตั้ง AtStartup SYSTEM จริง, interpreterอ่านได้โดย SYSTEM, config/cert pathชัดเจน, Task Last Run Result; task แบบ AtLogOn ใช้ไม่ได้ |
| `WINDOWS_NETWORK_READY` ค้าง | พฤติกรรมถูกต้องเมื่อยังไม่ตรวจ PIN field; locked state ไม่แปลว่า input_ready |
| `/wake_login` ไม่พิมพ์เอง | ต้องยืนยันหน้าจอจริง `/login <nonce>`; unattended focus detection ยังไม่มี |
| NumLock report ไม่มา | inspect USB enumeration, สลับ NumLock ที่ keyboardจริง, ถ้า hostยังไม่ส่ง LEDหลัง reconnectห้ามข้าม gate; เก็บเป็น compatibility issue |
| PIN ถูกแต่ไม่ได้เข้า | providerอาจไม่ auto-submit/ต้องกด Enter, incorrect focus/บัญชีอื่น/anti-hammering; ตรวจด้วยมือ ห้ามส่งซ้ำเพื่อเดา |
| ส่ง PIN แล้ว `UNKNOWN` | agent/USB/เครือข่ายอาจสะดุดหรือผล authไม่ยืนยัน ไม่ได้แปลว่ารหัสผิด; ตรวจ PC แล้วค่อย reset latch local |
| Password ผิดเมื่อภาษาไทย | US ASCII keyboard map ต้อง US layoutบน Secure Desktop; agentอ่าน layoutนี้ไม่ได้ เปลี่ยนเองก่อน nonce |
| ยืนยัน nonce ใช้ไม่ได้ | อายุ90s, boot/session/epoch/USBเปลี่ยน, agentเก่ากว่า7s, หรือมีงานอยู่; `/cancel` แล้วตรวจหน้าจอขอ `/login` ใหม่ |
| `previous attempt remains latched` | deliberate persistence เพื่อไม่ lockout; ตรวจบัญชี/หน้าจอก่อน `provision.py --reset-attempt` ทาง COM |
| Vault requires encryption/secure boot | defaultปฏิเสธชิปที่ยังไม่ harden; อ่าน security.md ไม่เปิด bypass เพื่อ credentialจริง |
| Telegram ไม่ตอบ | Wi-Fi 2.4GHz, DNS, SNTP, Telegram CA, webhook conflict, token/ID, private chat, poll backlog/rate limit; ไม่เปิด `setInsecure` |
| TLS ใช้ไม่ได้หลังนานหลายเดือน | ตรวจเวลา/cert expiry/root rotation เปลี่ยน trustผ่าน local provision ที่ตรวจสอบแล้ว |
| ข้อความบอตมาช้า | HTTP retry/notification queue; `/status` ดูผลล่าสุด nonceอาจหมดอายุแล้ว ไม่มี guarantee latency |
| เครื่องอยู่ BitLocker/Recovery | agentยังไม่พร้อม ใช้ recovery processปกติ ไม่มี credential injectionใน preboot |

Debug serial จงเก็บเฉพาะ error codes และสถานะ ห้ามเพิ่ม logging raw configuration, Telegram URL, HTTP Authorization หรือ report bytes ที่ประกอบเป็น PIN/Password
