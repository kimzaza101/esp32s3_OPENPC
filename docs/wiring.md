# USB และระบบไฟ

**ยังไม่ใช่ผังขารุ่นบอร์ดจริง:** ผู้ใช้แจ้งสกรีน `ESP32S3 2025-V1.4` มี COM และ USB, ตรวจ ROM ได้ S3/Flash16MB/PSRAM8MB แต่ยังไม่มี schematic ผู้ผลิต ห้ามตีความคำว่า “สอง USB” ว่า rail มีวงจรป้องกัน backfeed แยกกัน

แนวทางที่เลือกตามผู้ใช้คือ **bus-powered จาก PC เส้นเดียว** พอร์ตที่จะใช้ต้องเป็น Native USB OTG ที่พิสูจน์จาก schematic ของบอร์ดนั้น และพอร์ต PC ต้องจ่าย 5V standby ต่อเนื่องใน S5

```mermaid
flowchart LR
    PSU[PC PSU / 5V standby เมื่อมีไฟ AC] --> HOST[พอร์ต USB PC ที่ทดสอบ S5 แล้ว]
    HOST -->|VBUS 5V ผ่านสาย USB มาตรฐาน| NATIVE[พอร์ต USB native บน ESP32-S3]
    HOST <-->|D+ / USB data| NATIVE
    HOST <-->|D- / USB data| NATIVE
    HOST ---|GND| NATIVE
    NATIVE --> REG[วงจรจ่ายไฟเดิมบนบอร์ด]
    REG --> S3[ESP32-S3 / 3.3V]
    COM[พอร์ต COM / USB-UART] --- NOTE[ถอดออกขณะใช้งานปกติ]
```

| สัญญาณ | เส้นทางที่ต้องตรวจ |
|---|---|
| VBUS | PC 5V ไปพอร์ต native และ regulator เดิมของบอร์ด ไม่ต่อเข้าขา 3.3V |
| D+ | native USB route ไป GPIO20 บนชิป S3; ต้องตรวจ connector จริง |
| D- | native USB route ไป GPIO19 บนชิป S3; ต้องตรวจ connector จริง |
| GND | ผ่านสาย USB มาตรฐานร่วมกับ PC |
| COM | โดยทั่วไปเป็น UART bridge ใช้แฟลช/Serial ไม่ได้เปลี่ยน bridge ให้เป็น HID |

ข้อมูล GPIO มาจากเอกสารชิป ไม่ใช่การยืนยันว่าขาที่เห็นบนบอร์ดผู้ใช้ถูกเดินไว้เช่นนั้น

S3 มี USB OTG กับ USB Serial/JTAG ใช้ PHY ภายในร่วมกัน เฟิร์มแวร์นี้ใช้ OTG TinyUSB (`ARDUINO_USB_MODE=0`, CDC on boot ปิด), Serial ใช้ UART0 ผ่าน COM bridge native serial/JTAG ไม่ทำงานพร้อมกันบน PHY เดียวโดยอัตโนมัติ

## ขั้นตรวจไฟก่อนใช้งาน

1. ถ่าย/จดรุ่นบอร์ดและตรวจ schematic ว่า native VBUS รับไฟบอร์ดได้ รวมถึง flash size
2. ใช้สาย data USB มาตรฐานเส้นเดียว ไม่ต่อ adapter/5V pin/COM เพิ่ม
3. ปิดคอมด้วยตัวเองหลังบันทึกงาน ตรวจด้วย USB power meter ว่าไฟยังประมาณ 5V และบอร์ดไม่ brownout ระหว่าง Wi-Fi ส่งข้อมูล ทิ้งไว้อย่างน้อย 10 นาที
4. ทดสอบ shutdown/restart หลายรอบว่ามีช่วงตัด VBUS หรือไม่ หาก ESP รีเซ็ตจะรอ provisioning 30 s และทิ้งงานค้าง ไม่ resume PIN
5. หากไฟดับใน S5 แนวทางนี้ยังใช้ไม่ได้ ปรับเฉพาะ standby USB/ErP/Deep Sleep ตามคู่มือเมนบอร์ดและทดสอบใหม่ ไม่สมมติว่าพอร์ตสีใดมีไฟเสมอ

เมื่อถอด AC/ปิดสวิตช์ PSU เป็น G3 ทั้ง ESP และ Ethernet จะไม่มีไฟ WOL ทำงานไม่ได้ หลังไฟกลับต้องรอ router/Wi-Fi และพอร์ต standby กลับมาจริง

## เหตุผลที่ยังไม่ใช้ไฟแยก

ห้ามต่อ COM ที่มี VBUS และ native USB พร้อมกันโดยไม่ทราบวงจรของบอร์ด ระหว่าง flash/provision ใช้ COM อย่างเดียวและถอด native จาก PC ก่อน แล้วเปลี่ยนเป็น native เส้นเดียวตอนใช้งาน ทำให้ไม่มีโอกาสเอา output จากคนละแหล่งมาต่อชนกัน

Powered hub ไม่รับประกันว่าจะไม่ backfeed upstream ต้องมี upstream VBUS isolation ที่ผู้ผลิตระบุและทดสอบ Hub ที่ถูกต้องอาจเป็นทางเลือกภายหลัง แต่ต้องวิเคราะห์ power ownership และ VBUS ของ downstream ตอน host ปิด USB isolator บางรุ่นเป็น low-speed/ไม่มี HID full-speed หรือจ่ายไฟผ่าน DC/DC ร่วม จึงไม่ใช่คำตอบทั่วไป สายตัดเส้นแดงอย่างเดียวทำให้ self-powered device ขาด VBUS sensing และอาจค้าง attach ตอน host ไม่มีไฟ

หากเปลี่ยนเป็น self-powered จริง ต้องออกแบบ power mux/ideal diode ป้องกันย้อน, host VBUS sense ผ่าน divider/comparator, detach เมื่อ host VBUS หาย, GND/reference ที่เหมาะสม และตรวจทุก power sequence ตาม schematic รุ่นจริง เฟิร์มแวร์ปัจจุบันไม่ได้ implement self-powered VBUS sensing จึงไม่รองรับการต่อเช่นนั้น
