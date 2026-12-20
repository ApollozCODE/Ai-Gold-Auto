# AI Gold Bot (MT5)

บอทเทรดทองบน MetaTrader 5 ที่ใช้ AI **16 ตัว** โหวตกัน — เข้าออเดอร์เมื่อ AI เห็นตรงกันอย่างน้อย **75%** (12 จาก 16 ตัว) เท่านั้น

- **สายคำนวณ 11 ตัว**: Trend W1/D1/H4/H1/M15, EMA cross, RSI, MACD, Donchian, แนวรับ/แนวต้าน, ADX
- **สาย LLM 5 ตัว (Claude)**: อ่านภาพกราฟ, Price Action, หลายไทม์เฟรม, ผู้คุมความเสี่ยง, ฝ่ายค้าน
- ไม่ใส่ `ANTHROPIC_API_KEY` = ใช้ 11 ตัว (เกณฑ์ 75% = 9 ตัว)
- HOLD และ AI ที่ error นับเป็น "ไม่เห็นด้วย" (ปลอดภัยไว้ก่อน)
- ทุกออเดอร์มี SL/TP, เปิดได้สูงสุดตาม `MAX_POSITIONS`, เช็กสเปรด และลิมิตขาดทุนรายวัน
- วิเคราะห์ 1 รอบต่อ 1 แท่ง M15 · หน้า UI ที่ `http://127.0.0.1:8000` (หยุด/ทำงานต่อได้)

หน้าตัวอย่างหน้า UI (ข้อมูลจำลอง เปิดดูได้เลยไม่ต้องรันบอท): `docs/index.html`

## เริ่มใช้งาน (ต้องเป็น Windows — แพ็กเกจ MetaTrader5 ใช้ได้เฉพาะ Windows)
```bash
pip install -r requirements.txt
copy .env.example .env      # แล้วใส่ MT5_LOGIN / PASSWORD / SERVER / SYMBOL
python main.py
```
เปิดโปรแกรม MT5 ค้างไว้ และเปิดปุ่ม **Algo Trading**

**ลำดับที่แนะนำ:** รันโหมด `DRY_RUN=true` ให้ครบอย่างน้อย 1–2 สัปดาห์ → ดูประวัติ → ทดลองบัญชี demo → ค่อยตั้ง `DRY_RUN=false`

## แผงบนกราฟ MT5 (`mql5/AI_Gold_Panel.mq5`)
แสดงผลโหวตของ AI, เกณฑ์ 75%, บัญชี และสถานะบอทบนกราฟ MT5 โดยตรง (เป็น Indicator ไม่ส่งออเดอร์)
1. คัดลอก `AI_Gold_Panel.mq5` ไปที่ MT5 → File → Open Data Folder → `MQL5\Indicators`
2. เปิด MetaEditor กด **F7 (Compile)** แล้วลากอินดิเคเตอร์ **AI_Gold_Panel** ลงกราฟทอง
3. รัน `python main.py` — บอทจะเขียนสถานะลง `Common\Files\ai_gold_bot_state.txt` ทุก ~15 วินาที แผงอัปเดตเอง
- ปุ่ม **AI list [+]** เปิดรายชื่อ AI ทั้ง 16 ตัว เอาเมาส์ชี้ชื่อเพื่ออ่านเหตุผล
- ถ้าบอทหยุดส่งสถานะเกิน 2 นาที แผงจะขึ้น **OFFLINE**

## รหัสผ่านหน้า UI
หน้า UI ต้อง login ก่อนเสมอ ตั้ง `DASH_PASSWORD` (อย่างน้อย 8 ตัว) ใน `.env` — ถ้าไม่ตั้ง บอทจะสุ่มรหัสให้และพิมพ์ไว้ในหน้าจอตอนเปิด
- กรอกผิด 5 ครั้งจะถูกล็อกจาก IP นั้น 5 นาที · เซสชันหมดอายุตาม `SESSION_HOURS` (ค่าเริ่มต้น 12 ชม.)
- ถ้าจะเปิดให้เข้าจากนอกเครื่อง (`DASH_HOST=0.0.0.0`) **ต้องตั้ง `DASH_PASSWORD`** และควรเข้าผ่าน https (เช่น Cloudflare Tunnel / Tailscale) แล้วตั้ง `DASH_HTTPS=true` — รหัสผ่านผ่าน http ธรรมดาจะไม่ถูกเข้ารหัส

## อัพขึ้น GitHub
```bash
git init && git add . && git commit -m "AI gold bot"
git branch -M main
git remote add origin https://github.com/<ชื่อคุณ>/ai-gold-bot.git
git push -u origin main
```
`.env` ถูกใส่ใน `.gitignore` แล้ว **ห้าม commit รหัสผ่าน MT5 / API key** ขึ้น GitHub

## คำเตือน
- เห็นตรงกัน 75% **ไม่ได้แปลว่าชนะ 75%** และไม่รับประกันกำไร ยังไม่มี backtest ในโปรเจกต์นี้
- TP $10 / SL $2 (ค่าเริ่มต้น) แก้ได้ใน `.env` — ถ้าโบรกเกอร์ปฏิเสธ SL เพราะใกล้ราคาเกิน (stops level) ให้เพิ่ม `SL_USD`
- ทุนน้อย + leverage สูง ความเสี่ยงสูงมาก ใช้เงินที่ยอมเสียได้เท่านั้น
