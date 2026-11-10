# แผนทดสอบ

ผลจริงของรอบพัฒนาอยู่ `validation.md` ตารางด้านล่างคือ **สิ่งที่ต้องทดสอบกับฮาร์ดแวร์และผลที่คาดหวัง** ทุกช่องเริ่มเป็น NOT RUN ยกเว้นที่ระบุผลสังเกตเฉพาะส่วน ไม่มีผลผ่านโดยอนุมานจาก build

ใช้บัญชีทดสอบที่ไม่มีข้อมูลสำคัญและ credential ชั่วคราว เริ่มจากเช็ค supply/schematic โดยไม่พิมพ์รหัส จดเวลา/สถานะ/USB reset/Telegram messages แบบไม่บันทึกรหัส หยุดทันทีเมื่อปุ่มไปผิด field หรือมี lockout challenge

| กรณี | ขั้นทดสอบ | ผลที่ต้องได้ | ผลจริง |
|---|---|---|---|
| Native enumeration/LEDเท่านั้น | Diagnostic image + สายnativeเส้นเดียว | HIDreadyและhostLEDreportโดยไม่ส่งปุ่ม | PASS — HID/CDC COM5, LEDknown, NumLockON; ไม่ครอบคลุมkeystroke/S5 |
| บอร์ด/ไฟ | ตรวจรุ่น, native USB route, flash size, วัด S5 10 นาที | native OTG และ standby supply ยืนยัน | NOT RUN |
| เปิดเครื่องอยู่ | `/wake`, `/status`, `/login` เมื่อ target unlocked | ไม่พิมพ์ credential, ไม่ reboot PC | NOT RUN |
| Sleep | Sleep ด้วยมือแล้ว `/wake` | NIC ปลุก; agent กลับมา; ไม่ถือว่า UI พร้อมเอง | NOT RUN |
| S5 | บันทึกงาน, full shutdown, ตรวจ supply, `/wake` | wake ได้ตาม firmware/NIC; บันทึกชนิด shutdown | NOT RUN |
| Booting | `/wake_login` ระหว่าง Windows บูต | รอ agent/HID, ไม่พิมพ์ตาม delay | NOT RUN |
| หน้า PIN | เปิด provider, focus ช่องว่าง, `/login`, ยืนยัน nonce | หนึ่งครั้ง raw keypad; ไม่มี Enter ต่อท้าย | NOT RUN |
| Desktop | สั่ง `/wake_login` บน target unlocked | รายงาน already unlocked/Explorer ไม่ส่งปุ่ม | NOT RUN |
| ภาษาไทย | สลับ layout หน้า PIN, ทดสอบเลขด้วยบัญชีทดสอบ | raw keypad พิมพ์เลขถูก ต้องตรวจ providerจริง | NOT RUN |
| Password special keys | US layout, Caps OFF, รหัสทดสอบมี symbols | ข้อความ/Shift mapping ถูก; หนึ่ง Enter | NOT RUN |
| NumLock OFF/LED หาย | เปลี่ยน NumLock/ถอดเสียบ USB | ไม่พิมพ์จนมี LED ACK ใหม่และ ON | NOT RUN |
| เปลี่ยน PIN/password | เปลี่ยน Windows โดยยังไม่ rotate device | ลองได้หนึ่งครั้ง, ไม่ retry; inspect/reset local | NOT RUN |
| บัญชีอื่น/fast switching | console เป็นคนละ SID | ไม่ arm หรือพิมพ์ | NOT RUN |
| RDP | login RDP คนละ session | ไม่นับ RDP แทน physical console | NOT RUN |
| Duplicate/replay | ส่ง update เดิม/confirmation เดิมซ้ำ | ไม่เริ่ม second injection | NOT RUN |
| Unauthorized/flood | คนละ User/Chat/กลุ่มส่งคำสั่ง | ไม่ WOL/ไม่ส่ง key, ระบบยังตอบเจ้าของเมื่อมีทรัพยากร | NOT RUN |
| Wi-Fi หาย | ตัด Wi-Fi ระหว่างรอ/พิมพ์/ตรวจผล | evidence หมดอายุหยุด; ไม่ resume credential | NOT RUN |
| Telegram/TLS ล้ม | block bot, root ผิด, เวลาไม่พร้อม | ไม่ bypass TLS; recover polling; no fabricated success | NOT RUN |
| Agent TLS auth | CA ผิด/host ผิด/keyผิด/nonceผิด | ปฏิเสธหลักฐาน ไม่พิมพ์ | NOT RUN |
| USB หลุด | ระหว่างรอ confirm/พิมพ์ และเสียบใหม่ | invalidate nonce, release/abort, latchอยู่ | NOT RUN |
| ESP restart | reset หลังเริ่มส่งรหัส | latchอยู่, ทิ้ง pending, ไม่ resume | NOT RUN |
| Agent restart | restart ในช่วง confirm | boot_id เปลี่ยน, nonceเดิมใช้ไม่ได้ | NOT RUN |
| Cancel | `/cancel` ช่วง WOL/รอ/พิมพ์ | หยุดสิ่งที่ยังไม่ส่ง, แจ้งว่าย้อนปุ่มเดิมไม่ได้ | NOT RUN |
| ไฟดับ | ตัด AC หลังบันทึกงานแล้ว | G3 ปลุกไม่ได้; หลังคืนไฟบูตตาม policy, ไม่ resume login | NOT RUN |
| BitLocker/Recovery | ทดสอบภายใต้การควบคุม มี recovery key พร้อม | ไม่มี PIN injection, UNKNOWN | NOT RUN |
| NIC ไม่รองรับ S5 | shutdown แล้ว WOL ไม่ตื่น | timeout UNKNOWN, ไม่ตีความว่ารหัสผิด | NOT RUN |
| Prelogin task | cold boot โดยไม่ login | SYSTEM task/HTTPS ทำงานก่อนผู้ใช้ล็อกอิน | NOT RUN |
| ผลสำเร็จ | inject แล้ว WTS target unlock+Explorer | ต้องมีสองตัวอย่างใหม่ก่อน LOGIN_SUCCESS | NOT RUN |
| Vault security | board lab/secure และอ่าน flash อย่างควบคุม | productionปฏิเสธ lab; encrypted readback ตรวจจริง | NOT RUN |
| Lockout protection | pending failureแล้ว reset ESP/ส่งซ้ำ | ต้องไม่ยิงรหัสจนตรวจและ reset ผ่าน UART | NOT RUN |

Automated C++ ใช้ `src/core.cpp` และ `src/login_manager.cpp` จริงกับ stub hardware จึงตรวจ policy/ลำดับงาน แต่ไม่ตรวจ TinyUSB report delivery, driver, Wi-Fi, FreeRTOS timing หรือความพร้อม LogonUI ส่วน Python tests เปิด HTTPS loopback ด้วย cert ชั่วคราว ตรวจ CA/hostname/auth/body/nonce และ state classification ไม่ได้ล็อกหรือปลดล็อก Windows
