# Security review และข้อจำกัด

ขอบเขตคือเจ้าของบัญชีควบคุม PC ของตนผ่านบอต private chat อุปกรณ์ HID ที่มี credential ถือเป็นกุญแจเข้า PC แม้ใช้ Hello PIN ที่ผูกเครื่องก็ตาม

## มาตรการที่มีในโค้ด

- Telegram HTTPS ตรวจ root CA และชื่อ host ไม่มี `setInsecure()`; token provision ทาง UART ไม่ embed ใน firmware/source
- ตรวจทั้ง private chat ID และ sender User ID ปฏิเสธ bot sender, edited updates ไม่ถูกประมวลผล, จำกัดอายุ message 30 s และ rate 1.5 s (ยกเว้น cancel), queue จำกัด, WOL cooldown 30 s
- อ่าน update ID แบบ 64-bit และบันทึก offset ก่อนผลข้างเคียง; ตอน boot ทิ้ง pending updates ล่าสุด ไม่ resume งานล็อกอิน
- Agent TLS private CA ตรวจ hostname/IP SAN, bearer key สุ่ม 256-bit, challenge สุ่มใหม่ต่อ request และ echo, ตรวจ target SID ก่อนยอมรับหลักฐาน จำกัด body 256 bytes/สี่ worker และ socket timeout; firewall installer จำกัด ESP IP/Private network
- ก่อนพิมพ์ credential ต้องมี agent ใหม่ <7 s, physical console locked_target/logged_out, USB ready, LED report, ยืนยัน nonce 128-bit ภายใน 90 s ที่ผูก boot/session/epoch/USB generation
- Persist attempt latch ก่อนพิมพ์ และไม่ลองใหม่เมื่อหมดเวลา/USB หาย/reboot/cancel ล้าง latch ได้เมื่อเห็น target console unlocked + Explorer สองตัวอย่างใหม่ หรือ reset UART โดยผู้ใช้ที่ตรวจเครื่องแล้ว
- PIN ไม่มี Enter เพื่อหลีกเลี่ยง auto-submit แล้ว Enter ไปถึง Desktop; ไม่มี layout cycling หรือ tab navigation โดยเดา
- UART provisioning เปิดเฉพาะ 30 s แรกก่อน native HID เริ่ม ไม่ echo ข้อมูล ไม่ provision ผ่าน HTTP/Wi-Fi; secret bundle/key อยู่ `.local/` พร้อม ACL และไม่เข้า Git

## Vault: สิ่งที่เปิดจริงกับสิ่งที่ยังต้องจัดทำ

ใช้ data partition `vault` subtype 0x40 มี flag `encrypted`, เขียนด้วย `esp_partition_write` แบบ 32-byte aligned ไม่ใช้ NVS เก็บ PIN/token เพราะ flash encryption อย่างเดียวไม่ได้หมายความว่า NVS ปกติถูกเข้ารหัส ข้อมูล NVS ที่ใช้คือ offset กับ attempt latch เท่านั้น

Vault format ยังไม่มี MAC/AEAD หรือการกัน rollback ของข้อมูลเอง Flash Encryption ป้องกันการอ่าน plaintext ส่วน Secure Boot ตรวจโค้ดที่รัน ไม่ได้ทำให้ data partition มีความสมบูรณ์หรือป้องกันการนำ ciphertext เก่ากลับมาเขียน

Production profile ปฏิเสธ vault จนกว่า `esp_get_flash_encryption_mode()` จะเป็น Release, eFuse Secure Boot เปิด และ partition มี encrypted flag ครบ มาตรการนี้เป็น **เงื่อนไขขั้นต่ำ** ไม่ใช่ attestation ว่า bootloader/eFuses ถูก harden ครบ ต้องตรวจ debug/JTAG/ROM download policy, key protections และ signing เพิ่มด้วย

โปรไฟล์ reference/diagnostic เดิมใช้ prebuilt SDK/bootloader ส่วน `secure-sdk-check` และ `secure-release` สร้าง SDK/bootloader จาก source บน Arduino3.3.12/IDF5.5.5; release เปิดการเซ็น Secure Boot V2/Flash Encryption Release mode และถูกกัน generic upload ไว้ ดูขั้นเตรียมไฟล์ กุญแจ การตรวจ offline และ activation ที่ยังไม่ได้ทำใน [permanent-security.md](permanent-security.md) ไม่มีการ burn eFuse ในรอบเตรียมนี้ ผลตรวจไฟล์ไม่ใช่การยืนยันว่า hardware encryption/recovery ผ่านแล้ว **ห้าม flash unsigned image ลง secure-boot device**

`lab` เป็น opt-in ที่ข้ามเงื่อนไขเก็บ vault: บนชิปธรรมดา PIN, Wi-Fi password, bot token และ agent key อ่านออกจาก flash ได้ ใช้บัญชี/บอตทดสอบชั่วคราวเท่านั้น ข้อจำกัดนี้ถูกแจ้งเมื่อบูตและในคู่มือ ไม่อ้างว่า profile นี้ปลอดภัยสำหรับข้อมูลจริง

## ความเสี่ยงที่ยังเหลือ

| ความเสี่ยง | ผล/ขอบเขต |
|---|---|
| ไม่เห็น Secure Desktop focus | Manual confirmation ยังผิดได้; ไม่มี unattended login ที่รับประกัน field ถูกต้อง |
| UI เปลี่ยนหลัง snapshot | Polling อาจไม่เห็น transition สั้น ๆ, race ยังเป็นไปได้ ต้องทดสอบและควบคุม physical access |
| เครื่อง/Telegram account ถูกยึด | ผู้โจมตีอาจสั่งปลดล็อก; เปิด Telegram 2-step verification และจำกัดผู้ใช้ |
| PC ถูกยึดระดับ admin | spoof agent/อ่าน TLS key ได้; host trusted computing base ไม่ป้องกัน OS compromise |
| RAM มีข้อมูลลับ | Config credential คงใน RAM เพื่อใช้ซ้ำ; ล้างเฉพาะ staging buffer, ไม่อ้างว่า zeroize ทุก String copy |
| UART/physical access | ภายใน boot window ผู้มีสิทธิ์แตะบอร์ด provision/reset latch ได้; ต้องควบคุมการเข้าถึง |
| Flash security ผิด config | ตรวจ encryption+secure boot ไม่เท่ากับ production hardening ครบ |
| บอตสาธารณะโดน spam | Flood/Telegram rate limit ทำให้ unavailable ได้; เขียน offset เฉพาะคำสั่งที่รับจากเจ้าของ แต่ authorized flood ยังทำให้ NVS สึกได้ ไม่มี SLA |
| TLS/SNTP | NTP ไม่ได้รับ authentication; attacker ทำให้เวลาเพี้ยน/DoS ได้ ไม่ได้ใช้เวลาเป็นตัวพิสูจน์ field readiness |
| LAN spoofing / WOL | WOL ไม่เข้ารหัส/ไม่มี auth เป็นแค่ power-on บน LAN ไม่ใช่ login |
| USB disconnect ระหว่างส่ง | ปล่อยปุ่ม/หยุดงาน แต่ไม่ย้อนปุ่มที่ PC ได้รับไปแล้ว |
| PIN lockout | latch จำกัดระบบนี้เท่านั้น ไม่รู้จำนวนครั้งผิดจากผู้ใช้/อุปกรณ์อื่น |
| Explorer presence | สนับสนุนว่า shell เริ่ม แต่ไม่พิสูจน์ desktop แสดงภาพหรือแอปพร้อมทำงาน |

ไม่เก็บ password/PIN ใน log/Telegram, ไม่ส่ง Windows credential ผ่าน network, ไม่ติดตั้ง Auto Logon และไม่เปลี่ยน policy Windows ปิดความปลอดภัยเพื่อให้ทดสอบผ่าน

## การหมุนกุญแจและรหัส

สร้าง setup โฟลเดอร์ใหม่, เปลี่ยน PIN/Password ใน Windows ตามขั้นตอนปกติ, re-provision ผ่าน UART และทดสอบหนึ่งครั้งด้วยคนดูหน้าจอ ก่อน reset latch ต้องทราบสาเหตุความพยายามเดิม หาก token รั่ว revoke ผ่าน BotFather แล้ว provision ใหม่ ถ้า agent key/server key/CA key รั่วให้สร้าง trust ใหม่, เปลี่ยน agent และ device พร้อมกัน ไม่ส่งกุญแจผ่าน Telegram ใบรับรอง server อายุหนึ่งปี CA สองปี ต้องวางแผนหมุนก่อนหมดอายุ
