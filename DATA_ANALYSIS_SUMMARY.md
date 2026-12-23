# สรุปผลการอ่านและวิเคราะห์ชุดข้อมูลฝึกซ้อม P01–P20 (รายการ 59 | ระดับ ปวช.)

> เอกสารนี้จัดทำขึ้นจากการตรวจสอบและทำ **Full Profiling** ครบทุกแถวและทุกคอลัมน์ของไฟล์ข้อมูลจริงทั้ง 20 ชุดใน `data/` (`P01.xlsx` และ `P02.csv`–`P20.csv`) ร่วมกับการเปรียบเทียบกับเอกสารดัชนี [skill59-practice-index.pdf](./skill59-practice-index.pdf) (ฉบับปรับปรุง 20 ธันวาคม 2569) และ [README_P07-P20.md](./README_P07-P20.md)

## 1. ภาพรวมสรุป (Executive Summary)

- **จำนวนชุดข้อมูลทั้งหมด:** 20 ชุด (`P01`–`P20`) — ไฟล์ Excel 1 ไฟล์ (`P01.xlsx`) และไฟล์ CSV 19 ไฟล์ (`P02.csv`–`P20.csv`)
- **ขนาดข้อมูลรวมทั้งหมด:** 7,986,847,758 bytes (**7.99 GB** / **7.44 GiB**)
- **จำนวนเรคอร์ดรวมทั้งหมด:** **38,771,228 แถว** (ไม่นับแถวหัวตาราง) และมีคอลัมน์รวมกัน **362 คอลัมน์** โดยไม่พบแถวที่โครงสร้าง CSV ผิดรูป (`malformed_rows = 0` ทุกไฟล์)
- **ชุดข้อมูลขนาดใหญ่ที่สุด:** `P04.csv` (CFPB Consumer Complaint Database) ขนาด **6.07 GB** (19,988,450 แถว × 15 คอลัมน์) คิดเป็น **76.0%** ของพื้นที่เก็บข้อมูลทั้งหมด
- **ชุดข้อมูลขนาดเล็กที่สุด:** `P05.csv` (Eurostat Comext DS-045409) ขนาด **23.32 KB** (112 แถว × 19 คอลัมน์)
- **ไฟล์ที่มีขนาดใหญ่เกินเกณฑ์ GitHub (100 MiB = 104.86 MB) มี 6 ไฟล์:** `P02.csv`, `P03.csv`, `P04.csv`, `P06.csv`, `P19.csv`, `P20.csv` (และ `P17.csv` อยู่ที่ 104.13 MB / 99.30 MiB ซึ่งเกินเกณฑ์เตือน 50 MiB) — ด้วยเหตุนี้จึงกันโฟลเดอร์ `data/` ไว้ใน `.gitignore`

## 2. การเปรียบเทียบความสอดคล้องของแหล่งข้อมูล (Cross-Source Comparison)

| ประเด็นตรวจสอบ | `skill59-practice-index.pdf` | `README_P07-P20.md` | ไฟล์จริงใน `data/` | ข้อสรุป |
| --- | --- | --- | --- | --- |
| **ความครอบคลุมชุดข้อมูล** | ระบุครบ P01–P20 (20 ชุด) | ระบุเฉพาะ P07–P20 (14 ชุด) | มีครบทั้ง P01–P20 (20 ไฟล์) | P01–P06 ยังไม่มีคำอธิบายคอลัมน์และข้อควรอ่านใน `README_P07-P20.md` |
| **ชุดข้อมูล P20** | `UCI Census-Income (KDD)` (299,285 เรคอร์ด) | ระบุเป็น `USPTO PatentsView` (`ยังไม่มี`) | `P20.csv` เป็น `UCI Census-Income (KDD)` (299,285 × 42) | `README_P07-P20.md` ยังเป็นข้อมูลเก่าก่อนเปลี่ยน P20 ใน PDF ฉบับ 20 ธ.ค. 2569 |
| **ความตรงกันของจำนวนแถว** | P01–P03, P06–P20 ระบุจำนวนชัด; P04–P05 ระบุ "ตามตัวกรอง" | P07–P19 ระบุจำนวนแถว × คอลัมน์ | P01–P03, P06–P20 ตรงกัน **100% ทุกแถว**; P04 = 19,988,450; P05 = 112 | จำนวนเรคอร์ดในไฟล์จริงตรงกับตัวเลขเป้าหมายใน PDF ทุกชุด |
| **การตั้งชื่อไฟล์** | ไม่ระบุชื่อไฟล์ | ระบุชื่อไฟล์แบบยาว (เช่น `P07_nyc_311_2025_01_01_to_19.csv`) | ใช้ชื่อไฟล์สั้น (`P01.xlsx`, `P02.csv`–`P20.csv`) | สคริปต์วิเคราะห์ควรอ้างอิงชื่อสั้น `P01.xlsx` / `P02.csv`–`P20.csv` |
| **หัวตารางและรหัสพิเศษ** | ไม่ระบุรายละเอียด schema | ระบุข้อควรระวังบางส่วนของ P07–P19 | พบ `P02.csv` ไม่มี header, `P05.csv` ชื่อคอลัมน์ซ้ำ, `P11.csv` ใช้ `-1`, `P20.csv` ใช้ `?` | ต้องกำหนดพารามิเตอร์การอ่านไฟล์ให้เหมาะกับแต่ละชุด |

## 3. ตารางสรุปภาพรวมชุดข้อมูล P01–P20 (Master Overview)

| รหัส | ชุดข้อมูล | โดเมน | ไฟล์จริง | ขนาดไฟล์ | แถว × คอลัมน์ | คอลัมน์ที่มีค่าว่าง/NA | ขอบเขตตาม PDF |
| --- | --- | --- | --- | ---: | ---: | ---: | --- |
| P01 | UCI Online Retail | ค้าปลีกออนไลน์ | `P01.xlsx` | 23.72 MB | 541,909 × 8 | 2 / 8 | สหราชอาณาจักร | ธ.ค. 2010–ธ.ค. 2011 |
| P02 | HM Land Registry Price Paid Data | อสังหาริมทรัพย์ | `P02.csv` *(ไม่มี header)* | 162.69 MB | 932,974 × 16 | 4 / 16 | อังกฤษและเวลส์ | ชุดรายปี 2024 |
| P03 | USDA FoodData Central: Branded Foods | อาหารและโภชนาการ | `P03.csv` | 234.63 MB | 2,010,212 × 8 | 6 / 8 | รุ่น ต.ค. 2026 | เน้นน้ำตาลและโซเดียม |
| P04 | CFPB Consumer Complaint Database | การเงินและข้อร้องเรียน | `P04.csv` | 6.07 GB (5.65 GiB) | 19,988,450 × 15 | 8 / 15 | สหรัฐฯ | เลือกช่วงเวลาและประเภทบริการ |
| P05 | Eurostat Comext (DS-045409) | การค้าระหว่างประเทศ | `P05.csv` | 23.32 KB | 112 × 19 | 2 / 19 | สหภาพยุโรป | เลือกประเทศ สินค้า และเดือน |
| P06 | FAOSTAT: Crops and Livestock Products | เกษตรและปศุสัตว์ | `P06.csv` | 518.28 MB | 4,209,110 × 15 | 2 / 15 | หลายประเทศ | 1961–2024 |
| P07 | NYC 311 Service Requests | บริการสาธารณะ | `P07.csv` | 32.05 MB | 224,888 × 11 | 4 / 11 | นิวยอร์ก | 1–19 ม.ค. 2025 |
| P08 | BTS On-Time Performance | การบินและความตรงเวลา | `P08.csv` | 65.62 MB | 539,747 × 23 | 9 / 23 | เที่ยวบินสหรัฐฯ | ม.ค. 2025 |
| P09 | NYC TLC Yellow Taxi Trip Records | การเดินทางในเมือง | `P09.csv` | 47.30 MB | 443,698 × 19 | 4 / 19 | แท็กซี่เหลืองนิวยอร์ก | 1–5 ม.ค. 2025 |
| P10 | Seoul Ttareungi | จักรยานสาธารณะ | `P10.csv` | 41.56 MB | 327,599 × 10 | 0 / 10 | โซล | พ.ค.–ก.ค. 2016 |
| P11 | Great Britain Road Safety: STATS19 | ความปลอดภัยทางถนน | `P11.csv` | 42.73 MB | 311,189 × 38 | 0 / 38 | เหตุชนบนถนนในบริเตนใหญ่ | 2022–2024 |
| P12 | U.S. Census LODES | แรงงานและการเดินทาง | `P12.csv` | 54.89 MB | 703,750 × 16 | 0 / 16 | การเดินทางภายในรัฐไอดาโฮ | 2023 |
| P13 | UCI Beijing Multi-Site Air Quality | คุณภาพอากาศ | `P13.csv` | 28.02 MB | 420,768 × 17 | 12 / 17 | ปักกิ่ง | 12 สถานี | มี.ค. 2013–ก.พ. 2017 |
| P14 | NOAA Storm Events | สภาพอากาศรุนแรง | `P14.csv` | 46.26 MB | 337,640 × 19 | 4 / 19 | สหรัฐฯ | 2020–2024 |
| P15 | London Smart Meter Energy | การใช้พลังงานไฟฟ้า | `P15.csv` | 46.99 MB | 983,825 × 4 | 1 / 4 | ลอนดอน | 29 ครัวเรือน | 2011–2014 |
| P16 | UCI Covertype | ป่าไม้และภูมิประเทศ | `P16.csv` | 75.17 MB | 581,012 × 55 | 0 / 55 | พื้นที่ป่าในรัฐโคโลราโด | ชุดเต็ม |
| P17 | NYC Street Tree Census | สิ่งแวดล้อมเมือง | `P17.csv` | 104.13 MB | 683,788 × 16 | 6 / 16 | ต้นไม้ริมถนนนิวยอร์ก | สำรวจปี 2015 |
| P18 | Open University Learning Analytics | การเรียนรู้ออนไลน์ | `P18.csv` | 16.95 MB | 438,424 × 7 | 0 / 7 | กิจกรรมผู้เรียนในรายวิชา BBB | รอบ 2014J |
| P19 | Wikimedia Pageviews | สื่อดิจิทัลและยอดเข้าชม | `P19.csv` | 231.72 MB | 4,792,848 × 4 | 1 / 4 | ภาษาอังกฤษ | 2 ช่วงรายชั่วโมง | 15 ม.ค. 2025 |
| P20 | UCI Census-Income (KDD) | ประชากร แรงงาน และรายได้ | `P20.csv` | 143.50 MB | 299,285 × 42 | 1 / 42 | สำรวจประชากรสหรัฐฯ | 1994–1995 |

## 4. ข้อสังเกตสำคัญด้านคุณภาพข้อมูล (Data Quality Highlights)

1. **ไฟล์ไม่มีหัวตาราง (`P02.csv`):** ต้องส่ง `header=None` เมื่อโหลดด้วย Pandas/Polars/DuckDB และตั้งชื่อ 16 คอลัมน์ตามมาตรฐาน HM Land Registry เอง มิฉะนั้นข้อมูลแถวแรก (`320000` ปอนด์) จะหายไปกลายเป็นหัวตาราง
2. **ชื่อคอลัมน์ซ้ำและคอลัมน์ว่างทั้งชุด (`P05.csv`):** มีชื่อ `TIME_PERIOD` ซ้ำ 2 คอลัมน์ (ตำแหน่งที่ 16 มีค่า `2025`, ตำแหน่งที่ 17 ว่าง 100%) และ `Observation Value` (ตำแหน่งที่ 19) ว่าง 100%
3. **รูปแบบตัวแทนค่าขาดหาย (Missing Value Sentinels) ที่แตกต่างกัน:**
   - ใช้ช่องว่าง `""`: `P01`, `P02`, `P04`, `P06`, `P08`, `P09`, `P14`, `P15`, `P17`
   - ใช้ข้อความ `"NA"`: `P13` (12 คอลัมน์), `P20` (`hispanic_origin`), และปนใน `P03`, `P07`, `P19`
   - ใช้รหัส `-1` (STATS19): `P11`
   - ใช้เครื่องหมาย `?`: `P20` (`migration_*`, `mother_birth_country`, `birth_country`)
   - **ข้อควรระวัง False-Positive NA:** ใน `P17.csv` คำว่า `"None"` เป็นหมวดหมู่จริง (ไม่มีอุปกรณ์ป้องกัน/ผู้ดูแล) และใน `P19.csv` ค่า `"NA"`/`"NaN"`/`"null"` จำนวน 8 แถวอาจเป็นชื่อบทความ Wikipedia จริง ควรตั้ง `keep_default_na=False` แล้วค่อยจัดการค่าว่างเฉพาะจุด
4. **คอลัมน์รหัสที่มีเลข 0 นำหน้าหรือตัวเลขยาว:** `P06` (ใช้ `'` นำหน้า), `P07` (`incident_zip`), `P08` (`CRSDepTime`/`CRSArrTime`), `P10` (`rental_station_number`/`return_station_number`), `P12` (`w_geocode`, `h_geocode`, `*_fips`), `P17` (`zipcode`) — ควรอ่านเป็น `string`
5. **คอลัมน์ตัวเลขที่ต้องแปลงรูปแบบก่อนคำนวณ:** `P01.xlsx` (`InvoiceDate` เป็น Excel serial float) และ `P14.csv` (`DAMAGE_PROPERTY`/`DAMAGE_CROPS` มีหน่วย `K`, `M`, `B` ต่อท้าย)

## 5. รายละเอียดโครงสร้างและผล Profiling รายชุดข้อมูล (P01–P20)

> หมายเหตุการนับค่าขาดหาย (Missing): นับเฉพาะเซลล์ว่าง `""` และข้อความ `NA`, `N/A`, `NaN`, `null`, `NULL` (ไม่นับ `"None"` และยังไม่รวมรหัสเฉพาะโดเมนอย่าง `-1` ใน P11 หรือ `?` ใน P20)

### P01: UCI Online Retail (`P01.xlsx`)

- **ขนาดไฟล์:** 23.72 MB (23,715,344 bytes) | **ขนาดตาราง:** 541,909 แถว × 8 คอลัมน์ | **Encoding:** `xlsx-xml` | **จำนวนแถวใน PDF:** 541,909
- เป็นไฟล์เดียวในชุดที่อยู่ในรูปแบบ `.xlsx` (`xl/worksheets/sheet1.xml`)
- `InvoiceDate` เก็บเป็นเลขอนุกรมวันที่ของ Excel (float เช่น `40513.351389`)
- `InvoiceNo` มีทั้งตัวเลขและรหัสตัวอักษร (9,291 แถว เช่น ใบยกเลิกที่ขึ้นต้นด้วย `C`)
- `CustomerID` ว่าง 135,080 แถว (24.93%) และ `Description` ว่าง 1,454 แถว (0.27%)

| # | ชื่อคอลัมน์ | ชนิดข้อมูล (Inferred) | Non-Null | Missing (Empty + NA) | % Missing | ตัวอย่างค่า |
| ---: | --- | --- | ---: | ---: | ---: | --- |
| 1 | `InvoiceNo` | `string` | 541,909 | 0 | 0.00% | `536365`, `536366`, `536367` |
| 2 | `StockCode` | `string` | 541,909 | 0 | 0.00% | `85123A`, `71053`, `84406B` |
| 3 | `Description` | `string` | 540,455 | 1,454 | 0.27% | `WHITE HANGING HEART T-LIGHT HOLDER`, `WHITE METAL LANTERN`, `CREAM CUPID HEARTS COAT HANGER` |
| 4 | `Quantity` | `integer` | 541,909 | 0 | 0.00% | `6`, `8`, `2` |
| 5 | `InvoiceDate` | `float` | 541,909 | 0 | 0.00% | `40513.351388888892`, `40513.352777777778`, `40513.356944444444` |
| 6 | `UnitPrice` | `float` | 541,909 | 0 | 0.00% | `2.5499999999999998`, `3.39`, `2.75` |
| 7 | `CustomerID` | `integer` | 406,829 | 135,080 | 24.93% | `17850`, `13047`, `12583` |
| 8 | `Country` | `string` | 541,909 | 0 | 0.00% | `United Kingdom`, `France`, `Australia` |

### P02: HM Land Registry Price Paid Data (`P02.csv`)

- **ขนาดไฟล์:** 162.69 MB (162,693,950 bytes) | **ขนาดตาราง:** 932,974 แถว × 16 คอลัมน์ | **Encoding:** `utf-8-sig` | **จำนวนแถวใน PDF:** 932,974
- **ไม่มีแถวหัวตาราง (Headerless CSV):** ทั้ง 932,974 แถวเป็นข้อมูลจริงทั้งหมด (16 คอลัมน์มาตรฐานของ HM Land Registry: Transaction ID, Price, Date of Transfer, Postcode, Property Type, Old/New, Duration, PAON, SAON, Street, Locality, Town/City, District, County, PPD Category Type, Record Status)
- `col_09` (SAON) ว่าง 86.84%, `col_11` (Locality) ว่าง 62.01%, `col_10` (Street) ว่าง 1.61%, `col_04` (Postcode) ว่าง 0.29%

| # | ชื่อคอลัมน์ | ชนิดข้อมูล (Inferred) | Non-Null | Missing (Empty + NA) | % Missing | ตัวอย่างค่า |
| ---: | --- | --- | ---: | ---: | ---: | --- |
| 1 | `col_01` | `string` | 932,974 | 0 | 0.00% | `{2ACACE8D-176B-295E-E063-4804A8C0B0EB}`, `{2ACACE8D-176C-295E-E063-4804A8C0B0EB}`, `{2ACACE8D-176D-295E-E063-4804A8C0B0EB}` |
| 2 | `col_02` | `integer` | 932,974 | 0 | 0.00% | `320000`, `291000`, `337250` |
| 3 | `col_03` | `datetime/date` | 932,974 | 0 | 0.00% | `2024-03-20 00:00`, `2024-04-26 00:00`, `2024-03-28 00:00` |
| 4 | `col_04` | `string` | 930,239 | 2,735 | 0.29% | `NR9 5FP`, `NR20 3UF`, `NR18 0SQ` |
| 5 | `col_05` | `string` | 932,974 | 0 | 0.00% | `D`, `T`, `S` |
| 6 | `col_06` | `string` | 932,974 | 0 | 0.00% | `Y`, `N` |
| 7 | `col_07` | `string` | 932,974 | 0 | 0.00% | `F`, `L` |
| 8 | `col_08` | `string` | 932,974 | 0 | 0.00% | `24`, `8`, `5` |
| 9 | `col_09` | `string` | 122,810 | 810,164 | 86.84% | `FLAT 92`, `18`, `FLAT` |
| 10 | `col_10` | `string` | 917,997 | 14,977 | 1.61% | `DUSTY MILLER DRIVE`, `CLIFTONVILLE DRIVE`, `BOURNE DRIFT` |
| 11 | `col_11` | `string` | 354,451 | 578,523 | 62.01% | `EASTON`, `PORINGLAND`, `OLD CATTON` |
| 12 | `col_12` | `string` | 932,974 | 0 | 0.00% | `NORWICH`, `DEREHAM`, `WYMONDHAM` |
| 13 | `col_13` | `string` | 932,974 | 0 | 0.00% | `SOUTH NORFOLK`, `BRECKLAND`, `BROADLAND` |
| 14 | `col_14` | `string` | 932,974 | 0 | 0.00% | `NORFOLK`, `NORTH SOMERSET`, `SOMERSET` |
| 15 | `col_15` | `string` | 932,974 | 0 | 0.00% | `A`, `B` |
| 16 | `col_16` | `string` | 932,974 | 0 | 0.00% | `A` |

### P03: USDA FoodData Central: Branded Foods (`P03.csv`)

- **ขนาดไฟล์:** 234.63 MB (234,632,888 bytes) | **ขนาดตาราง:** 2,010,212 แถว × 8 คอลัมน์ | **Encoding:** `utf-8-sig` | **จำนวนแถวใน PDF:** 2,010,212
- มีข้อมูลโภชนาการขาดหายใน `nutrition_basis_from_serving_unit` (13.03%), `total_sugar_g_per_100` (10.44%), และ `sodium_mg_per_100` (6.46%)
- `brand` มีทั้งค่าว่าง (1,849 แถว) และ literal `"NA"` (461 แถว); `product_name` ว่าง 1 แถว

| # | ชื่อคอลัมน์ | ชนิดข้อมูล (Inferred) | Non-Null | Missing (Empty + NA) | % Missing | ตัวอย่างค่า |
| ---: | --- | --- | ---: | ---: | ---: | --- |
| 1 | `fdc_id` | `integer` | 2,010,212 | 0 | 0.00% | `344604`, `344605`, `344606` |
| 2 | `product_name` | `string` | 2,010,211 | 1 | 0.00% | `Tutturosso Green 14.5oz. NSA Italian Di...`, `Tutturosso Green 14.5oz. Italian Diced ...`, `Honeysuckle White Fresh 97% Ground Whit...` |
| 3 | `brand` | `string` | 2,007,902 | 2,310 (1,849 + 461 NA) | 0.11% | `Red Gold`, `Cargill`, `Kellogg Company US` |
| 4 | `food_category` | `string` | 1,999,582 | 10,630 | 0.53% | `Pies/Pastries - Sweet (Shelf Stable)`, `Biscuits/Cookies (Shelf Stable)`, `Fruit - Prepared/Processed (Shelf Stable)` |
| 5 | `market_country` | `string` | 2,010,212 | 0 | 0.00% | `United States`, `New Zealand`, `US` |
| 6 | `nutrition_basis_from_serving_unit` | `string` | 1,748,306 | 261,906 | 13.03% | `100 g`, `100 mL` |
| 7 | `total_sugar_g_per_100` | `float` | 1,800,253 | 209,959 | 10.44% | `2.44`, `0.0`, `30.7` |
| 8 | `sodium_mg_per_100` | `float` | 1,880,267 | 129,945 | 6.46% | `203.0`, `67.0`, `103.0` |

### P04: CFPB Consumer Complaint Database (`P04.csv`)

- **ขนาดไฟล์:** 6.07 GB (5.65 GiB) (6,070,624,923 bytes) | **ขนาดตาราง:** 19,988,450 แถว × 15 คอลัมน์ | **Encoding:** `utf-8-sig` | **จำนวนแถวใน PDF:** ตามตัวกรอง
- **ไฟล์ใหญ่ที่สุดในชุด:** ขนาด 6.07 GB (5,789.40 MiB) มี **19,988,450 แถว × 15 คอลัมน์** (คิดเป็น 76.0% ของขนาดไฟล์ทั้งหมด และ 51.6% ของจำนวนแถวรวมทั้ง 20 ชุด)
- ในไฟล์ export ชุดนี้ไม่มีคอลัมน์ข้อความบรรยายคำร้อง (`Consumer complaint narrative`)
- `Tags` ว่าง 95.73% และ `Company public response` ว่าง 44.45%; `ZIP code` มีรูปแบบปกปิดบางส่วน (เช่น `782XX`)

| # | ชื่อคอลัมน์ | ชนิดข้อมูล (Inferred) | Non-Null | Missing (Empty + NA) | % Missing | ตัวอย่างค่า |
| ---: | --- | --- | ---: | ---: | ---: | --- |
| 1 | `Date received` | `datetime/date` | 19,988,450 | 0 | 0.00% | `2023-08-11`, `2024-09-03`, `2024-10-08` |
| 2 | `Product` | `string` | 19,988,450 | 0 | 0.00% | `Credit reporting, credit repair service...`, `Credit reporting or other personal cons...`, `Student loan` |
| 3 | `Sub-product` | `string` | 19,753,175 | 235,275 | 1.18% | `Credit reporting`, `Federal student loan servicing`, `Credit card debt` |
| 4 | `Issue` | `string` | 19,988,444 | 6 | 0.00% | `Incorrect information on your report`, `Dealing with your lender or servicer`, `Improper use of your report` |
| 5 | `Sub-issue` | `string` | 19,028,158 | 960,292 | 4.80% | `Information belongs to someone else`, `Account information incorrect`, `Public record information inaccurate` |
| 6 | `Company public response` | `string` | 11,104,440 | 8,884,010 | 44.45% | `Company has responded to the consumer a...`, `Company has responded to the consumer a...`, `Company has responded to the consumer a...` |
| 7 | `Company` | `string` | 19,988,450 | 0 | 0.00% | `Experian Information Solutions Inc.`, `TRANSUNION INTERMEDIATE HOLDINGS, INC.`, `EQUIFAX, INC.` |
| 8 | `State` | `string` | 19,923,859 | 64,591 | 0.32% | `TX`, `SC`, `CA` |
| 9 | `ZIP code` | `string` | 19,983,843 | 4,607 | 0.02% | `75234`, `782XX`, `29577` |
| 10 | `Tags` | `string` | 854,119 | 19,134,331 | 95.73% | `Older American`, `Servicemember`, `Older American, Servicemember` |
| 11 | `Submitted via` | `string` | 19,988,450 | 0 | 0.00% | `Web`, `Postal mail`, `Phone` |
| 12 | `Date sent to company` | `datetime/date` | 19,988,450 | 0 | 0.00% | `2023-08-11`, `2024-09-03`, `2024-10-09` |
| 13 | `Company response to consumer` | `string` | 19,988,429 | 21 | 0.00% | `Closed with explanation`, `Closed with non-monetary relief`, `Untimely response` |
| 14 | `Timely response?` | `string` | 19,988,450 | 0 | 0.00% | `Yes`, `No` |
| 15 | `Complaint ID` | `integer` | 19,988,450 | 0 | 0.00% | `7385283`, `7385802`, `7385801` |

### P05: Eurostat Comext (DS-045409) (`P05.csv`)

- **ขนาดไฟล์:** 23.32 KB (23,320 bytes) | **ขนาดตาราง:** 112 แถว × 19 คอลัมน์ | **Encoding:** `utf-8-sig` | **จำนวนแถวใน PDF:** ตามตัวกรอง
- **ไฟล์เล็กที่สุดในชุด:** มีเพียง **112 แถว × 19 คอลัมน์** (23.32 KB) เป็นข้อมูลรายปี `2025`, `product = TOTAL`, `flow = IMPORT/EXPORT`, `indicators = VALUE_IN_EUROS`
- **พบชื่อคอลัมน์ซ้ำ:** คอลัมน์ที่ 16 และ 17 ใช้ชื่อ `TIME_PERIOD` เหมือนกัน โดยคอลัมน์ที่ 17 และคอลัมน์ที่ 19 (`Observation Value`) ว่าง 100% (ค่าตัวเลขจริงอยู่ที่ `OBS_VALUE` คอลัมน์ที่ 18)

| # | ชื่อคอลัมน์ | ชนิดข้อมูล (Inferred) | Non-Null | Missing (Empty + NA) | % Missing | ตัวอย่างค่า |
| ---: | --- | --- | ---: | ---: | ---: | --- |
| 1 | `STRUCTURE` | `string` | 112 | 0 | 0.00% | `dataflow` |
| 2 | `STRUCTURE_ID` | `string` | 112 | 0 | 0.00% | `ESTAT:DS-045409$DEFAULTVIEW(1.0)` |
| 3 | `STRUCTURE_NAME` | `string` | 112 | 0 | 0.00% | `DEF_DISS_DS-045409_` |
| 4 | `freq` | `string` | 112 | 0 | 0.00% | `A` |
| 5 | `Frequency` | `string` | 112 | 0 | 0.00% | `Annual` |
| 6 | `reporter` | `string` | 112 | 0 | 0.00% | `AT`, `BE`, `BG` |
| 7 | `REPORTER` | `string` | 112 | 0 | 0.00% | `Austria`, `Belgium (incl. Luxembourg 'LU' -> 1998)`, `Bulgaria` |
| 8 | `partner` | `string` | 112 | 0 | 0.00% | `EXT_EU27_2020`, `INT_EU27_2020` |
| 9 | `PARTNER` | `string` | 112 | 0 | 0.00% | `Extra-EU27 (from 2020)`, `Intra-EU27 (from 2020)` |
| 10 | `product` | `string` | 112 | 0 | 0.00% | `TOTAL` |
| 11 | `PRODUCT` | `string` | 112 | 0 | 0.00% | `Total` |
| 12 | `flow` | `integer` | 112 | 0 | 0.00% | `1`, `2` |
| 13 | `FLOW` | `string` | 112 | 0 | 0.00% | `IMPORT`, `EXPORT` |
| 14 | `indicators` | `string` | 112 | 0 | 0.00% | `VALUE_IN_EUROS` |
| 15 | `INDICATORS` | `string` | 112 | 0 | 0.00% | `VALUE_IN_EUROS` |
| 16 | `TIME_PERIOD` | `integer` | 112 | 0 | 0.00% | `2025` |
| 17 | `TIME_PERIOD` | `empty` | 0 | 112 | 100.00% | — |
| 18 | `OBS_VALUE` | `integer` | 112 | 0 | 0.00% | `44016473285`, `60615599187`, `159919198963` |
| 19 | `Observation Value` | `empty` | 0 | 112 | 100.00% | — |

### P06: FAOSTAT: Crops and Livestock Products (`P06.csv`)

- **ขนาดไฟล์:** 518.28 MB (518,279,797 bytes) | **ขนาดตาราง:** 4,209,110 แถว × 15 คอลัมน์ | **Encoding:** `utf-8-sig` | **จำนวนแถวใน PDF:** 4,209,110
- `Area Code (M49)` และ `Item Code (CPC)` มีเครื่องหมาย `'` นำหน้า (เช่น `'004`, `'01371`) เพื่อรักษาเลขศูนย์นำหน้า
- `Note` ว่าง 98.02% และ `Value` ว่าง 2.24% (94,355 แถว)

| # | ชื่อคอลัมน์ | ชนิดข้อมูล (Inferred) | Non-Null | Missing (Empty + NA) | % Missing | ตัวอย่างค่า |
| ---: | --- | --- | ---: | ---: | ---: | --- |
| 1 | `Area Code` | `integer` | 4,209,110 | 0 | 0.00% | `2`, `3`, `4` |
| 2 | `Area Code (M49)` | `string` | 4,209,110 | 0 | 0.00% | `'004`, `'008`, `'012` |
| 3 | `Area` | `string` | 4,209,110 | 0 | 0.00% | `Afghanistan`, `Albania`, `Algeria` |
| 4 | `Item Code` | `integer` | 4,209,110 | 0 | 0.00% | `221`, `711`, `515` |
| 5 | `Item Code (CPC)` | `string` | 4,209,110 | 0 | 0.00% | `'01371`, `'01654`, `'01341` |
| 6 | `Item` | `string` | 4,209,110 | 0 | 0.00% | `Almonds, in shell`, `Anise, badian, coriander, cumin, carawa...`, `Apples` |
| 7 | `Element Code` | `integer` | 4,209,110 | 0 | 0.00% | `5312`, `5412`, `5510` |
| 8 | `Element` | `string` | 4,209,110 | 0 | 0.00% | `Area harvested`, `Yield`, `Production` |
| 9 | `Year Code` | `integer` | 4,209,110 | 0 | 0.00% | `1961`, `1962`, `1963` |
| 10 | `Year` | `integer` | 4,209,110 | 0 | 0.00% | `1961`, `1962`, `1963` |
| 11 | `Unit` | `string` | 4,209,110 | 0 | 0.00% | `ha`, `kg/ha`, `t` |
| 12 | `Value` | `float` | 4,114,755 | 94,355 | 2.24% | `0.000000`, `5900.000000`, `6000.000000` |
| 13 | `Flag` | `string` | 4,209,110 | 0 | 0.00% | `A`, `E`, `X` |
| 14 | `Note` | `string` | 83,290 | 4,125,820 | 98.02% | `Unofficial figure` |
| 15 | `Flag Description` | `string` | 4,209,110 | 0 | 0.00% | `Official figure`, `Estimated value`, `Figure from external organization` |

### P07: NYC 311 Service Requests (`P07.csv`)

- **ขนาดไฟล์:** 32.05 MB (32,051,543 bytes) | **ขนาดตาราง:** 224,888 แถว × 11 คอลัมน์ | **Encoding:** `utf-8-sig` | **จำนวนแถวใน PDF:** 224,888
- ตรงกับ `README_P07-P20.md` ทุกมิติ (`224,888 × 11`) ตัดที่อยู่และพิกัดละเอียดออกแล้ว
- `closed_date` ว่าง 1,710 แถว (0.76%) แสดงถึงคำร้องที่ยังไม่ปิด; `descriptor` มีทั้งค่าว่าง (936) และ `"NA"` (2,554)

| # | ชื่อคอลัมน์ | ชนิดข้อมูล (Inferred) | Non-Null | Missing (Empty + NA) | % Missing | ตัวอย่างค่า |
| ---: | --- | --- | ---: | ---: | ---: | --- |
| 1 | `unique_key` | `integer` | 224,888 | 0 | 0.00% | `63577994`, `63584096`, `63581480` |
| 2 | `created_date` | `datetime/date` | 224,888 | 0 | 0.00% | `2025-01-01T00:00:12.000`, `2025-01-01T00:00:13.000`, `2025-01-01T00:00:17.000` |
| 3 | `closed_date` | `datetime/date` | 223,178 | 1,710 | 0.76% | `2025-01-02T17:05:54.000`, `2025-01-01T00:05:19.000`, `2025-01-01T09:01:06.000` |
| 4 | `agency` | `string` | 224,888 | 0 | 0.00% | `NYPD`, `HPD`, `DOT` |
| 5 | `complaint_type` | `string` | 224,888 | 0 | 0.00% | `Noise - Residential`, `Illegal Fireworks`, `HEAT/HOT WATER` |
| 6 | `descriptor` | `string` | 221,398 | 3,490 (936 + 2,554 NA) | 1.55% | `Loud Music/Party`, `APARTMENT ONLY`, `ENTIRE BUILDING` |
| 7 | `location_type` | `string` | 204,597 | 20,291 (20,250 + 41 NA) | 9.02% | `Residential Building/House`, `Street/Sidewalk`, `RESIDENTIAL BUILDING` |
| 8 | `incident_zip` | `integer` | 223,457 | 1,431 | 0.64% | `10466`, `11211`, `11230` |
| 9 | `borough` | `string` | 224,888 | 0 | 0.00% | `BRONX`, `BROOKLYN`, `MANHATTAN` |
| 10 | `status` | `string` | 224,888 | 0 | 0.00% | `Closed`, `Open`, `In Progress` |
| 11 | `open_data_channel_type` | `string` | 224,888 | 0 | 0.00% | `MOBILE`, `ONLINE`, `PHONE` |

### P08: BTS On-Time Performance (`P08.csv`)

- **ขนาดไฟล์:** 65.62 MB (65,623,572 bytes) | **ขนาดตาราง:** 539,747 แถว × 23 คอลัมน์ | **Encoding:** `utf-8-sig` | **จำนวนแถวใน PDF:** 539,747
- ตรงกับ `README_P07-P20.md` (`539,747 × 23`)
- `CancellationCode` มีค่าเฉพาะเที่ยวบินที่ถูกยกเลิก (ว่าง 96.98%); คอลัมน์แยกสาเหตุดีเลย์ 5 คอลัมน์ (`CarrierDelay`–`LateAircraftDelay`) ว่าง 81.82% (มีข้อมูล 98,130 แถว)
- `CRSDepTime` และ `CRSArrTime` เป็นเวลาแบบ HHMM (มีเลข 0 นำหน้า เช่น `0659`) ควรระวังการอ่านเป็น integer

| # | ชื่อคอลัมน์ | ชนิดข้อมูล (Inferred) | Non-Null | Missing (Empty + NA) | % Missing | ตัวอย่างค่า |
| ---: | --- | --- | ---: | ---: | ---: | --- |
| 1 | `FlightDate` | `datetime/date` | 539,747 | 0 | 0.00% | `2025-01-01`, `2025-01-02`, `2025-01-03` |
| 2 | `Reporting_Airline` | `string` | 539,747 | 0 | 0.00% | `AA`, `AS`, `B6` |
| 3 | `Flight_Number_Reporting_Airline` | `integer` | 539,747 | 0 | 0.00% | `1`, `2`, `3` |
| 4 | `Origin` | `string` | 539,747 | 0 | 0.00% | `JFK`, `LAX`, `MSY` |
| 5 | `OriginCityName` | `string` | 539,747 | 0 | 0.00% | `New York, NY`, `Los Angeles, CA`, `New Orleans, LA` |
| 6 | `OriginState` | `string` | 539,747 | 0 | 0.00% | `NY`, `CA`, `LA` |
| 7 | `Dest` | `string` | 539,747 | 0 | 0.00% | `LAX`, `JFK`, `LAS` |
| 8 | `DestCityName` | `string` | 539,747 | 0 | 0.00% | `Los Angeles, CA`, `New York, NY`, `Las Vegas, NV` |
| 9 | `DestState` | `string` | 539,747 | 0 | 0.00% | `CA`, `NY`, `NV` |
| 10 | `CRSDepTime` | `integer` | 539,747 | 0 | 0.00% | `0659`, `0700`, `0800` |
| 11 | `DepDelay` | `float` | 523,824 | 15,923 | 2.95% | `-3.00`, `-7.00`, `-4.00` |
| 12 | `CRSArrTime` | `integer` | 539,747 | 0 | 0.00% | `1020`, `1026`, `1035` |
| 13 | `ArrDelay` | `float` | 522,269 | 17,478 | 3.24% | `-7.00`, `2.00`, `-17.00` |
| 14 | `Cancelled` | `float` | 539,747 | 0 | 0.00% | `0.00`, `1.00` |
| 15 | `CancellationCode` | `string` | 16,312 | 523,435 | 96.98% | `A`, `B`, `C` |
| 16 | `Diverted` | `float` | 539,747 | 0 | 0.00% | `0.00`, `1.00` |
| 17 | `AirTime` | `float` | 522,269 | 17,478 | 3.24% | `345.00`, `353.00`, `347.00` |
| 18 | `Distance` | `float` | 539,747 | 0 | 0.00% | `2475.00`, `2248.00`, `837.00` |
| 19 | `CarrierDelay` | `float` | 98,130 | 441,617 | 81.82% | `204.00`, `0.00`, `122.00` |
| 20 | `WeatherDelay` | `float` | 98,130 | 441,617 | 81.82% | `0.00`, `40.00`, `37.00` |
| 21 | `NASDelay` | `float` | 98,130 | 441,617 | 81.82% | `41.00`, `25.00`, `0.00` |
| 22 | `SecurityDelay` | `float` | 98,130 | 441,617 | 81.82% | `0.00`, `5.00`, `22.00` |
| 23 | `LateAircraftDelay` | `float` | 98,130 | 441,617 | 81.82% | `0.00`, `316.00`, `33.00` |

### P09: NYC TLC Yellow Taxi Trip Records (`P09.csv`)

- **ขนาดไฟล์:** 47.30 MB (47,296,463 bytes) | **ขนาดตาราง:** 443,698 แถว × 19 คอลัมน์ | **Encoding:** `utf-8-sig` | **จำนวนแถวใน PDF:** 443,698
- ตรงกับ `README_P07-P20.md` (`443,698 × 19`) หน่วยระยะทางต้นทางเป็นไมล์
- 4 คอลัมน์ (`passenger_count`, `RatecodeID`, `congestion_surcharge`, `Airport_fee`) ว่างพร้อมกัน 31,110 แถว (7.01%); ค่าโดยสาร/ค่าธรรมเนียมบางแถวมีค่าติดลบ (รายการปรับปรุง/คืนเงิน)

| # | ชื่อคอลัมน์ | ชนิดข้อมูล (Inferred) | Non-Null | Missing (Empty + NA) | % Missing | ตัวอย่างค่า |
| ---: | --- | --- | ---: | ---: | ---: | --- |
| 1 | `VendorID` | `integer` | 443,698 | 0 | 0.00% | `1`, `2`, `7` |
| 2 | `tpep_pickup_datetime` | `datetime/date` | 443,698 | 0 | 0.00% | `2025-01-01 00:18:38.000000`, `2025-01-01 00:32:40.000000`, `2025-01-01 00:44:04.000000` |
| 3 | `tpep_dropoff_datetime` | `datetime/date` | 443,698 | 0 | 0.00% | `2025-01-01 00:26:59.000000`, `2025-01-01 00:35:13.000000`, `2025-01-01 00:46:01.000000` |
| 4 | `passenger_count` | `integer` | 412,588 | 31,110 | 7.01% | `1`, `3`, `2` |
| 5 | `trip_distance` | `float` | 443,698 | 0 | 0.00% | `1.6`, `0.5`, `0.6` |
| 6 | `RatecodeID` | `integer` | 412,588 | 31,110 | 7.01% | `1`, `5`, `99` |
| 7 | `PULocationID` | `integer` | 443,698 | 0 | 0.00% | `229`, `236`, `141` |
| 8 | `DOLocationID` | `integer` | 443,698 | 0 | 0.00% | `237`, `141`, `244` |
| 9 | `payment_type` | `integer` | 443,698 | 0 | 0.00% | `1`, `2`, `4` |
| 10 | `fare_amount` | `float` | 443,698 | 0 | 0.00% | `10`, `5.1`, `7.2` |
| 11 | `extra` | `float` | 443,698 | 0 | 0.00% | `3.5`, `1`, `-1` |
| 12 | `mta_tax` | `float` | 443,698 | 0 | 0.00% | `0.5`, `-0.5`, `0` |
| 13 | `tip_amount` | `float` | 443,698 | 0 | 0.00% | `3`, `2.02`, `2` |
| 14 | `tolls_amount` | `float` | 443,698 | 0 | 0.00% | `0`, `20.32`, `6.94` |
| 15 | `improvement_surcharge` | `float` | 443,698 | 0 | 0.00% | `1`, `-1`, `0` |
| 16 | `total_amount` | `float` | 443,698 | 0 | 0.00% | `18`, `12.12`, `12.1` |
| 17 | `congestion_surcharge` | `float` | 412,588 | 31,110 | 7.01% | `2.5`, `0`, `-2.5` |
| 18 | `Airport_fee` | `float` | 412,588 | 31,110 | 7.01% | `0`, `1.75`, `-1.75` |
| 19 | `cbd_congestion_fee` | `float` | 443,698 | 0 | 0.00% | `0`, `0.75`, `-0.75` |

### P10: Seoul Ttareungi (`P10.csv`)

- **ขนาดไฟล์:** 41.56 MB (41,556,512 bytes) | **ขนาดตาราง:** 327,599 แถว × 10 คอลัมน์ | **Encoding:** `utf-8-sig` | **จำนวนแถวใน PDF:** 327,599
- ตรงกับ `README_P07-P20.md` (`327,599 × 10`), **ไม่มีค่าว่าง (0%)** ในทุกคอลัมน์
- ชื่อสถานีเป็นภาษาเกาหลี (UTF-8); `rental_station_number` และ `return_station_number` มีเลข 0 นำหน้า (เช่น `00209`) ควรอ่านเป็น string

| # | ชื่อคอลัมน์ | ชนิดข้อมูล (Inferred) | Non-Null | Missing (Empty + NA) | % Missing | ตัวอย่างค่า |
| ---: | --- | --- | ---: | ---: | ---: | --- |
| 1 | `rental_time` | `datetime/date` | 327,599 | 0 | 0.00% | `2016-05-01 00:09:59`, `2016-05-01 00:09:29`, `2016-05-01 00:09:18` |
| 2 | `rental_station_number` | `integer` | 327,599 | 0 | 0.00% | `00209`, `00137`, `00114` |
| 3 | `rental_station_name` | `string` | 327,599 | 0 | 0.00% | `유진투자증권빌딩 앞`, `신촌기차역입구 교차로`, `홍대입구역 8번출구 앞` |
| 4 | `return_time` | `datetime/date` | 327,599 | 0 | 0.00% | `2016-05-01 00:16:46`, `2016-05-01 00:16:48`, `2016-05-01 00:16:51` |
| 5 | `return_station_number` | `string` | 327,599 | 0 | 0.00% | `00215`, `00120`, `00124` |
| 6 | `return_station_name` | `string` | 327,599 | 0 | 0.00% | `여의도고교 앞`, `신수동 사거리`, `서강대 정문 건너편` |
| 7 | `duration_minutes` | `integer` | 327,599 | 0 | 0.00% | `6`, `7`, `10` |
| 8 | `distance_metres` | `float` | 327,599 | 0 | 0.00% | `990.00`, `980.00`, `950.00` |
| 9 | `rental_station_id` | `string` | 327,599 | 0 | 0.00% | `ST-55`, `ST-39`, `ST-20` |
| 10 | `return_station_id` | `string` | 327,599 | 0 | 0.00% | `ST-64`, `ST-22`, `ST-26` |

### P11: Great Britain Road Safety: STATS19 (`P11.csv`)

- **ขนาดไฟล์:** 42.73 MB (42,727,908 bytes) | **ขนาดตาราง:** 311,189 แถว × 38 คอลัมน์ | **Encoding:** `utf-8-sig` | **จำนวนแถวใน PDF:** 311,189
- ตรงกับ `README_P07-P20.md` (`311,189 × 38`)
- ไม่มีช่องว่าง/NA แต่ใช้รหัส **`-1`** เป็นค่า missing/unknown ตามมาตรฐาน STATS19 (เช่น `local_authority_district`, `junction_control`, `enhanced_severity_collision`)

| # | ชื่อคอลัมน์ | ชนิดข้อมูล (Inferred) | Non-Null | Missing (Empty + NA) | % Missing | ตัวอย่างค่า |
| ---: | --- | --- | ---: | ---: | ---: | --- |
| 1 | `collision_index` | `string` | 311,189 | 0 | 0.00% | `2022170M11542`, `2022170S41352`, `2022070018133` |
| 2 | `collision_year` | `integer` | 311,189 | 0 | 0.00% | `2022`, `2023`, `2024` |
| 3 | `police_force` | `integer` | 311,189 | 0 | 0.00% | `17`, `7`, `4` |
| 4 | `collision_severity` | `integer` | 311,189 | 0 | 0.00% | `3`, `2`, `1` |
| 5 | `number_of_vehicles` | `integer` | 311,189 | 0 | 0.00% | `3`, `2`, `1` |
| 6 | `number_of_casualties` | `integer` | 311,189 | 0 | 0.00% | `3`, `2`, `1` |
| 7 | `date` | `datetime/date` | 311,189 | 0 | 0.00% | `2022-09-23`, `2022-09-06`, `2022-01-08` |
| 8 | `day_of_week` | `integer` | 311,189 | 0 | 0.00% | `6`, `3`, `7` |
| 9 | `time` | `string` | 311,189 | 0 | 0.00% | `08:20`, `16:05`, `17:55` |
| 10 | `local_authority_district` | `integer` | 311,189 | 0 | 0.00% | `-1` |
| 11 | `local_authority_ons_district` | `string` | 311,189 | 0 | 0.00% | `E06000002`, `E06000004`, `E06000007` |
| 12 | `local_authority_highway` | `string` | 311,189 | 0 | 0.00% | `E06000002`, `E06000004`, `E06000007` |
| 13 | `local_authority_highway_current` | `string` | 311,189 | 0 | 0.00% | `E06000002`, `E06000004`, `E06000007` |
| 14 | `first_road_class` | `integer` | 311,189 | 0 | 0.00% | `3`, `1`, `4` |
| 15 | `first_road_number` | `integer` | 311,189 | 0 | 0.00% | `66`, `135`, `62` |
| 16 | `road_type` | `integer` | 311,189 | 0 | 0.00% | `3`, `6`, `1` |
| 17 | `speed_limit` | `integer` | 311,189 | 0 | 0.00% | `50`, `40`, `70` |
| 18 | `junction_detail_historic` | `integer` | 311,189 | 0 | 0.00% | `5`, `3`, `0` |
| 19 | `junction_detail` | `integer` | 311,189 | 0 | 0.00% | `0`, `13`, `19` |
| 20 | `junction_control` | `integer` | 311,189 | 0 | 0.00% | `4`, `-1`, `2` |
| 21 | `second_road_class` | `integer` | 311,189 | 0 | 0.00% | `3`, `6`, `0` |
| 22 | `second_road_number` | `integer` | 311,189 | 0 | 0.00% | `172`, `0`, `-1` |
| 23 | `pedestrian_crossing_human_control_historic` | `integer` | 311,189 | 0 | 0.00% | `0`, `-1`, `9` |
| 24 | `pedestrian_crossing_physical_facilities_historic` | `integer` | 311,189 | 0 | 0.00% | `0`, `5`, `1` |
| 25 | `pedestrian_crossing` | `integer` | 311,189 | 0 | 0.00% | `0`, `15`, `13` |
| 26 | `light_conditions` | `integer` | 311,189 | 0 | 0.00% | `1`, `7`, `4` |
| 27 | `weather_conditions` | `integer` | 311,189 | 0 | 0.00% | `1`, `5`, `2` |
| 28 | `road_surface_conditions` | `integer` | 311,189 | 0 | 0.00% | `1`, `2`, `4` |
| 29 | `special_conditions_at_site` | `integer` | 311,189 | 0 | 0.00% | `0`, `5`, `4` |
| 30 | `carriageway_hazards_historic` | `integer` | 311,189 | 0 | 0.00% | `0`, `-1`, `2` |
| 31 | `carriageway_hazards` | `integer` | 311,189 | 0 | 0.00% | `0`, `21`, `13` |
| 32 | `urban_or_rural_area` | `integer` | 311,189 | 0 | 0.00% | `2`, `1`, `3` |
| 33 | `did_police_officer_attend_scene_of_accident` | `integer` | 311,189 | 0 | 0.00% | `1`, `2`, `3` |
| 34 | `trunk_road_flag` | `integer` | 311,189 | 0 | 0.00% | `2`, `1`, `-1` |
| 35 | `enhanced_severity_collision` | `integer` | 311,189 | 0 | 0.00% | `-1`, `3`, `7` |
| 36 | `collision_injury_based` | `integer` | 311,189 | 0 | 0.00% | `0`, `1` |
| 37 | `collision_adjusted_severity_serious` | `float` | 311,189 | 0 | 0.00% | `0.1228`, `0.07984`, `0.03815` |
| 38 | `collision_adjusted_severity_slight` | `float` | 311,189 | 0 | 0.00% | `0.8772`, `0.92016`, `0.96185` |

### P12: U.S. Census LODES (`P12.csv`)

- **ขนาดไฟล์:** 54.89 MB (54,893,630 bytes) | **ขนาดตาราง:** 703,750 แถว × 16 คอลัมน์ | **Encoding:** `utf-8-sig` | **จำนวนแถวใน PDF:** 703,750
- ตรงกับ `README_P07-P20.md` (`703,750 × 16`), **ไม่มีค่าว่าง (0%)**
- `w_geocode`, `h_geocode`, `home_county_fips`, `work_county_fips` แม้ประกอบด้วยตัวเลขล้วน แต่เป็นรหัสพื้นที่ (ควรอ่านเป็น string เพื่อไม่ให้สูญเสียรูปแบบ/ความหมาย)

| # | ชื่อคอลัมน์ | ชนิดข้อมูล (Inferred) | Non-Null | Missing (Empty + NA) | % Missing | ตัวอย่างค่า |
| ---: | --- | --- | ---: | ---: | ---: | --- |
| 1 | `w_geocode` | `integer` | 703,750 | 0 | 0.00% | `160010001011000`, `160010001011001`, `160010001011002` |
| 2 | `h_geocode` | `integer` | 703,750 | 0 | 0.00% | `160010001012003`, `160010001012004`, `160010001012010` |
| 3 | `S000` | `integer` | 703,750 | 0 | 0.00% | `2`, `1`, `3` |
| 4 | `SA01` | `integer` | 703,750 | 0 | 0.00% | `2`, `1`, `0` |
| 5 | `SA02` | `integer` | 703,750 | 0 | 0.00% | `0`, `1`, `2` |
| 6 | `SA03` | `integer` | 703,750 | 0 | 0.00% | `0`, `1`, `2` |
| 7 | `SE01` | `integer` | 703,750 | 0 | 0.00% | `1`, `2`, `0` |
| 8 | `SE02` | `integer` | 703,750 | 0 | 0.00% | `1`, `0`, `2` |
| 9 | `SE03` | `integer` | 703,750 | 0 | 0.00% | `0`, `1`, `2` |
| 10 | `SI01` | `integer` | 703,750 | 0 | 0.00% | `0`, `1`, `2` |
| 11 | `SI02` | `integer` | 703,750 | 0 | 0.00% | `0`, `1`, `2` |
| 12 | `SI03` | `integer` | 703,750 | 0 | 0.00% | `2`, `1`, `0` |
| 13 | `createdate` | `integer` | 703,750 | 0 | 0.00% | `20251202` |
| 14 | `data_year` | `integer` | 703,750 | 0 | 0.00% | `2023` |
| 15 | `home_county_fips` | `integer` | 703,750 | 0 | 0.00% | `16001`, `16005`, `16007` |
| 16 | `work_county_fips` | `integer` | 703,750 | 0 | 0.00% | `16001`, `16003`, `16005` |

### P13: UCI Beijing Multi-Site Air Quality (`P13.csv`)

- **ขนาดไฟล์:** 28.02 MB (28,015,403 bytes) | **ขนาดตาราง:** 420,768 แถว × 17 คอลัมน์ | **Encoding:** `utf-8-sig` | **จำนวนแถวใน PDF:** 420,768
- ตรงกับ `README_P07-P20.md` (`420,768 × 17`)
- ใช้ literal **`"NA"`** แทนค่าขาดหายใน 12 คอลัมน์ (สูงสุดคือ `CO` 4.92% / 20,701 แถว และ `O3` 3.16% / 13,277 แถว)

| # | ชื่อคอลัมน์ | ชนิดข้อมูล (Inferred) | Non-Null | Missing (Empty + NA) | % Missing | ตัวอย่างค่า |
| ---: | --- | --- | ---: | ---: | ---: | --- |
| 1 | `year` | `integer` | 420,768 | 0 | 0.00% | `2013`, `2014`, `2015` |
| 2 | `month` | `integer` | 420,768 | 0 | 0.00% | `3`, `4`, `5` |
| 3 | `day` | `integer` | 420,768 | 0 | 0.00% | `1`, `2`, `3` |
| 4 | `hour` | `integer` | 420,768 | 0 | 0.00% | `0`, `1`, `2` |
| 5 | `PM2.5` | `float` | 412,029 | 8,739 (NA) | 2.08% | `4`, `8`, `7` |
| 6 | `PM10` | `float` | 414,319 | 6,449 (NA) | 1.53% | `4`, `8`, `7` |
| 7 | `SO2` | `float` | 411,747 | 9,021 (NA) | 2.14% | `4`, `5`, `11` |
| 8 | `NO2` | `float` | 408,652 | 12,116 (NA) | 2.88% | `7`, `10`, `11` |
| 9 | `CO` | `integer` | 400,067 | 20,701 (NA) | 4.92% | `300`, `400`, `500` |
| 10 | `O3` | `float` | 407,491 | 13,277 (NA) | 3.16% | `77`, `73`, `72` |
| 11 | `TEMP` | `float` | 420,370 | 398 (NA) | 0.09% | `-0.7`, `-1.1`, `-1.4` |
| 12 | `PRES` | `float` | 420,375 | 393 (NA) | 0.09% | `1023`, `1023.2`, `1023.5` |
| 13 | `DEWP` | `float` | 420,365 | 403 (NA) | 0.10% | `-18.8`, `-18.2`, `-19.4` |
| 14 | `RAIN` | `float` | 420,378 | 390 (NA) | 0.09% | `0`, `0.1`, `0.4` |
| 15 | `wd` | `string` | 418,946 | 1,822 (NA) | 0.43% | `NNW`, `N`, `NW` |
| 16 | `WSPM` | `float` | 420,450 | 318 (NA) | 0.08% | `4.4`, `4.7`, `5.6` |
| 17 | `station` | `string` | 420,768 | 0 | 0.00% | `Aotizhongxin`, `Changping`, `Dingling` |

### P14: NOAA Storm Events (`P14.csv`)

- **ขนาดไฟล์:** 46.26 MB (46,255,998 bytes) | **ขนาดตาราง:** 337,640 แถว × 19 คอลัมน์ | **Encoding:** `utf-8-sig` | **จำนวนแถวใน PDF:** 337,640
- ตรงกับ `README_P07-P20.md` (`337,640 × 19`)
- `MAGNITUDE_TYPE` ว่าง 60.48% และ `MAGNITUDE` ว่าง 48.05%; `DAMAGE_PROPERTY` (ว่าง 22.13%) และ `DAMAGE_CROPS` (ว่าง 21.98%) เก็บเป็นข้อความพร้อมตัวคูณหน่วย เช่น `0.00K`, `15.00K` ต้องแปลงเป็นตัวเลขก่อนคำนวณ

| # | ชื่อคอลัมน์ | ชนิดข้อมูล (Inferred) | Non-Null | Missing (Empty + NA) | % Missing | ตัวอย่างค่า |
| ---: | --- | --- | ---: | ---: | ---: | --- |
| 1 | `EVENT_ID` | `integer` | 337,640 | 0 | 0.00% | `902190`, `898391`, `899120` |
| 2 | `EPISODE_ID` | `integer` | 337,640 | 0 | 0.00% | `149684`, `149048`, `149149` |
| 3 | `BEGIN_DATE_TIME` | `datetime/date` | 337,640 | 0 | 0.00% | `24-JUN-20 16:20:00`, `20-JUN-20 19:30:00`, `03-JUN-20 15:50:00` |
| 4 | `END_DATE_TIME` | `datetime/date` | 337,640 | 0 | 0.00% | `24-JUN-20 16:20:00`, `20-JUN-20 19:30:00`, `03-JUN-20 15:50:00` |
| 5 | `YEAR` | `integer` | 337,640 | 0 | 0.00% | `2020`, `2021`, `2022` |
| 6 | `MONTH_NAME` | `string` | 337,640 | 0 | 0.00% | `June`, `May`, `February` |
| 7 | `EVENT_TYPE` | `string` | 337,640 | 0 | 0.00% | `Thunderstorm Wind`, `Hail`, `High Wind` |
| 8 | `STATE` | `string` | 337,640 | 0 | 0.00% | `GEORGIA`, `KANSAS`, `COLORADO` |
| 9 | `CZ_TYPE` | `string` | 337,640 | 0 | 0.00% | `C`, `Z` |
| 10 | `CZ_NAME` | `string` | 337,640 | 0 | 0.00% | `WORTH`, `NORTON`, `CHEYENNE` |
| 11 | `SOURCE` | `string` | 337,640 | 0 | 0.00% | `911 Call Center`, `Public`, `Trained Spotter` |
| 12 | `MAGNITUDE` | `float` | 175,392 | 162,248 | 48.05% | `50.00`, `1.00`, `0.75` |
| 13 | `MAGNITUDE_TYPE` | `string` | 133,442 | 204,198 | 60.48% | `EG`, `MG`, `ES` |
| 14 | `INJURIES_DIRECT` | `integer` | 337,640 | 0 | 0.00% | `0`, `2`, `1` |
| 15 | `INJURIES_INDIRECT` | `integer` | 337,640 | 0 | 0.00% | `0`, `1`, `4` |
| 16 | `DEATHS_DIRECT` | `integer` | 337,640 | 0 | 0.00% | `0`, `1`, `3` |
| 17 | `DEATHS_INDIRECT` | `integer` | 337,640 | 0 | 0.00% | `0`, `1`, `5` |
| 18 | `DAMAGE_PROPERTY` | `string` | 262,920 | 74,720 | 22.13% | `0.00K`, `15.00K`, `10.00K` |
| 19 | `DAMAGE_CROPS` | `string` | 263,439 | 74,201 | 21.98% | `0.00K`, `0.01K`, `0.20K` |

### P15: London Smart Meter Energy (`P15.csv`)

- **ขนาดไฟล์:** 46.99 MB (46,990,650 bytes) | **ขนาดตาราง:** 983,825 แถว × 4 คอลัมน์ | **Encoding:** `utf-8-sig` | **จำนวนแถวใน PDF:** 983,825
- ตรงกับ `README_P07-P20.md` (`983,825 × 4`)
- ทุกแถวเป็น `tariff_group = Std`; `consumption_kwh_per_half_hour` ว่างเพียง 29 แถว (~0.00%)

| # | ชื่อคอลัมน์ | ชนิดข้อมูล (Inferred) | Non-Null | Missing (Empty + NA) | % Missing | ตัวอย่างค่า |
| ---: | --- | --- | ---: | ---: | ---: | --- |
| 1 | `household_id` | `string` | 983,825 | 0 | 0.00% | `MAC000002`, `MAC000003`, `MAC000004` |
| 2 | `tariff_group` | `string` | 983,825 | 0 | 0.00% | `Std` |
| 3 | `timestamp` | `datetime/date` | 983,825 | 0 | 0.00% | `2012-10-12 00:30:00.0000000`, `2012-10-12 01:00:00.0000000`, `2012-10-12 01:30:00.0000000` |
| 4 | `consumption_kwh_per_half_hour` | `float` | 983,796 | 29 | 0.00% | `0`, `0.143`, `0.663` |

### P16: UCI Covertype (`P16.csv`)

- **ขนาดไฟล์:** 75.17 MB (75,170,111 bytes) | **ขนาดตาราง:** 581,012 แถว × 55 คอลัมน์ | **Encoding:** `utf-8-sig` | **จำนวนแถวใน PDF:** 581,012
- ตรงกับ `README_P07-P20.md` (`581,012 × 55`), **ไม่มีค่าว่าง (0%)**
- ข้อมูลตัวเลขล้วนทั้งหมด: 10 คอลัมน์ภูมิประเทศ + 4 one-hot (`wilderness_area_1..4`) + 40 one-hot (`soil_type_1..40`) + 1 target (`cover_type`)

| # | ชื่อคอลัมน์ | ชนิดข้อมูล (Inferred) | Non-Null | Missing (Empty + NA) | % Missing | ตัวอย่างค่า |
| ---: | --- | --- | ---: | ---: | ---: | --- |
| 1 | `elevation` | `integer` | 581,012 | 0 | 0.00% | `2596`, `2590`, `2804` |
| 2 | `aspect` | `integer` | 581,012 | 0 | 0.00% | `51`, `56`, `139` |
| 3 | `slope` | `integer` | 581,012 | 0 | 0.00% | `3`, `2`, `9` |
| 4 | `horizontal_distance_to_hydrology` | `integer` | 581,012 | 0 | 0.00% | `258`, `212`, `268` |
| 5 | `vertical_distance_to_hydrology` | `integer` | 581,012 | 0 | 0.00% | `0`, `-6`, `65` |
| 6 | `horizontal_distance_to_roadways` | `integer` | 581,012 | 0 | 0.00% | `510`, `390`, `3180` |
| 7 | `hillshade_9am` | `integer` | 581,012 | 0 | 0.00% | `221`, `220`, `234` |
| 8 | `hillshade_noon` | `integer` | 581,012 | 0 | 0.00% | `232`, `235`, `238` |
| 9 | `hillshade_3pm` | `integer` | 581,012 | 0 | 0.00% | `148`, `151`, `135` |
| 10 | `horizontal_distance_to_fire_points` | `integer` | 581,012 | 0 | 0.00% | `6279`, `6225`, `6121` |
| 11 | `wilderness_area_1` | `integer` | 581,012 | 0 | 0.00% | `1`, `0` |
| 12 | `wilderness_area_2` | `integer` | 581,012 | 0 | 0.00% | `0`, `1` |
| 13 | `wilderness_area_3` | `integer` | 581,012 | 0 | 0.00% | `0`, `1` |
| 14 | `wilderness_area_4` | `integer` | 581,012 | 0 | 0.00% | `0`, `1` |
| 15 | `soil_type_1` | `integer` | 581,012 | 0 | 0.00% | `0`, `1` |
| 16 | `soil_type_2` | `integer` | 581,012 | 0 | 0.00% | `0`, `1` |
| 17 | `soil_type_3` | `integer` | 581,012 | 0 | 0.00% | `0`, `1` |
| 18 | `soil_type_4` | `integer` | 581,012 | 0 | 0.00% | `0`, `1` |
| 19 | `soil_type_5` | `integer` | 581,012 | 0 | 0.00% | `0`, `1` |
| 20 | `soil_type_6` | `integer` | 581,012 | 0 | 0.00% | `0`, `1` |
| 21 | `soil_type_7` | `integer` | 581,012 | 0 | 0.00% | `0`, `1` |
| 22 | `soil_type_8` | `integer` | 581,012 | 0 | 0.00% | `0`, `1` |
| 23 | `soil_type_9` | `integer` | 581,012 | 0 | 0.00% | `0`, `1` |
| 24 | `soil_type_10` | `integer` | 581,012 | 0 | 0.00% | `0`, `1` |
| 25 | `soil_type_11` | `integer` | 581,012 | 0 | 0.00% | `0`, `1` |
| 26 | `soil_type_12` | `integer` | 581,012 | 0 | 0.00% | `0`, `1` |
| 27 | `soil_type_13` | `integer` | 581,012 | 0 | 0.00% | `0`, `1` |
| 28 | `soil_type_14` | `integer` | 581,012 | 0 | 0.00% | `0`, `1` |
| 29 | `soil_type_15` | `integer` | 581,012 | 0 | 0.00% | `0`, `1` |
| 30 | `soil_type_16` | `integer` | 581,012 | 0 | 0.00% | `0`, `1` |
| 31 | `soil_type_17` | `integer` | 581,012 | 0 | 0.00% | `0`, `1` |
| 32 | `soil_type_18` | `integer` | 581,012 | 0 | 0.00% | `0`, `1` |
| 33 | `soil_type_19` | `integer` | 581,012 | 0 | 0.00% | `0`, `1` |
| 34 | `soil_type_20` | `integer` | 581,012 | 0 | 0.00% | `0`, `1` |
| 35 | `soil_type_21` | `integer` | 581,012 | 0 | 0.00% | `0`, `1` |
| 36 | `soil_type_22` | `integer` | 581,012 | 0 | 0.00% | `0`, `1` |
| 37 | `soil_type_23` | `integer` | 581,012 | 0 | 0.00% | `0`, `1` |
| 38 | `soil_type_24` | `integer` | 581,012 | 0 | 0.00% | `0`, `1` |
| 39 | `soil_type_25` | `integer` | 581,012 | 0 | 0.00% | `0`, `1` |
| 40 | `soil_type_26` | `integer` | 581,012 | 0 | 0.00% | `0`, `1` |
| 41 | `soil_type_27` | `integer` | 581,012 | 0 | 0.00% | `0`, `1` |
| 42 | `soil_type_28` | `integer` | 581,012 | 0 | 0.00% | `0`, `1` |
| 43 | `soil_type_29` | `integer` | 581,012 | 0 | 0.00% | `1`, `0` |
| 44 | `soil_type_30` | `integer` | 581,012 | 0 | 0.00% | `0`, `1` |
| 45 | `soil_type_31` | `integer` | 581,012 | 0 | 0.00% | `0`, `1` |
| 46 | `soil_type_32` | `integer` | 581,012 | 0 | 0.00% | `0`, `1` |
| 47 | `soil_type_33` | `integer` | 581,012 | 0 | 0.00% | `0`, `1` |
| 48 | `soil_type_34` | `integer` | 581,012 | 0 | 0.00% | `0`, `1` |
| 49 | `soil_type_35` | `integer` | 581,012 | 0 | 0.00% | `0`, `1` |
| 50 | `soil_type_36` | `integer` | 581,012 | 0 | 0.00% | `0`, `1` |
| 51 | `soil_type_37` | `integer` | 581,012 | 0 | 0.00% | `0`, `1` |
| 52 | `soil_type_38` | `integer` | 581,012 | 0 | 0.00% | `0`, `1` |
| 53 | `soil_type_39` | `integer` | 581,012 | 0 | 0.00% | `0`, `1` |
| 54 | `soil_type_40` | `integer` | 581,012 | 0 | 0.00% | `0`, `1` |
| 55 | `cover_type` | `integer` | 581,012 | 0 | 0.00% | `5`, `2`, `1` |

### P17: NYC Street Tree Census (`P17.csv`)

- **ขนาดไฟล์:** 104.13 MB (104,127,646 bytes) | **ขนาดตาราง:** 683,788 แถว × 16 คอลัมน์ | **Encoding:** `utf-8-sig` | **จำนวนแถวใน PDF:** 683,788
- ตรงกับ `README_P07-P20.md` (`683,788 × 16`), ขนาดไฟล์ 104.13 MB (99.30 MiB)
- 6 คอลัมน์ (`health`, `spc_latin`, `spc_common`, `steward`, `guards`, `sidewalk`) ว่าง ~4.62% (~31,615–31,619 แถว) ซึ่งสอดคล้องกับสถานะต้นไม้ตาย/ตอไม้ (`Dead`/`Stump`)
- ค่า `"None"` ใน `guards` และ `steward` เป็นค่าหมวดหมู่จริง (หมายถึงไม่มีอุปกรณ์ป้องกัน/ผู้ดูแล) ไม่ใช่ null

| # | ชื่อคอลัมน์ | ชนิดข้อมูล (Inferred) | Non-Null | Missing (Empty + NA) | % Missing | ตัวอย่างค่า |
| ---: | --- | --- | ---: | ---: | ---: | --- |
| 1 | `tree_id` | `integer` | 683,788 | 0 | 0.00% | `3`, `4`, `7` |
| 2 | `created_at` | `datetime/date` | 683,788 | 0 | 0.00% | `2015-05-19T00:00:00.000`, `2015-05-20T00:00:00.000`, `2015-05-21T00:00:00.000` |
| 3 | `tree_dbh` | `integer` | 683,788 | 0 | 0.00% | `24`, `20`, `3` |
| 4 | `stump_diam` | `integer` | 683,788 | 0 | 0.00% | `0`, `3`, `31` |
| 5 | `curb_loc` | `string` | 683,788 | 0 | 0.00% | `OnCurb`, `OffsetFromCurb` |
| 6 | `status` | `string` | 683,788 | 0 | 0.00% | `Alive`, `Dead`, `Stump` |
| 7 | `health` | `string` | 652,172 | 31,616 | 4.62% | `Good`, `Poor`, `Fair` |
| 8 | `spc_latin` | `string` | 652,169 | 31,619 | 4.62% | `Quercus palustris`, `Betula pendula`, `Tilia cordata` |
| 9 | `spc_common` | `string` | 652,169 | 31,619 | 4.62% | `pin oak`, `silver birch`, `littleleaf linden` |
| 10 | `steward` | `string` | 652,173 | 31,615 | 4.62% | `1or2`, `3or4`, `None` |
| 11 | `guards` | `string` | 652,172 | 31,616 | 4.62% | `None`, `Helpful`, `Harmful` |
| 12 | `sidewalk` | `string` | 652,172 | 31,616 | 4.62% | `Damage`, `NoDamage` |
| 13 | `user_type` | `string` | 683,788 | 0 | 0.00% | `NYC Parks Staff`, `TreesCount Staff`, `Volunteer` |
| 14 | `zipcode` | `integer` | 683,788 | 0 | 0.00% | `10474`, `10455`, `10459` |
| 15 | `boroname` | `string` | 683,788 | 0 | 0.00% | `Bronx`, `Queens`, `Manhattan` |
| 16 | `nta_name` | `string` | 683,788 | 0 | 0.00% | `Hunts Point`, `Longwood`, `Melrose South-Mott Haven North` |

### P18: Open University Learning Analytics (`P18.csv`)

- **ขนาดไฟล์:** 16.95 MB (16,953,914 bytes) | **ขนาดตาราง:** 438,424 แถว × 7 คอลัมน์ | **Encoding:** `utf-8-sig` | **จำนวนแถวใน PDF:** 438,424
- ตรงกับ `README_P07-P20.md` (`438,424 × 7`), **ไม่มีค่าว่าง (0%)**
- `date` เป็นจำนวนเต็ม (มีค่าติดลบได้) แสดงจำนวนวันนับจากวันเปิดรอบเรียน `2014J`

| # | ชื่อคอลัมน์ | ชนิดข้อมูล (Inferred) | Non-Null | Missing (Empty + NA) | % Missing | ตัวอย่างค่า |
| ---: | --- | --- | ---: | ---: | ---: | --- |
| 1 | `code_module` | `string` | 438,424 | 0 | 0.00% | `BBB` |
| 2 | `code_presentation` | `string` | 438,424 | 0 | 0.00% | `2014J` |
| 3 | `id_student` | `integer` | 438,424 | 0 | 0.00% | `598581`, `598769`, `597744` |
| 4 | `id_site` | `integer` | 438,424 | 0 | 0.00% | `913528`, `913534`, `913474` |
| 5 | `date` | `integer` | 438,424 | 0 | 0.00% | `-9`, `-8`, `-7` |
| 6 | `sum_click` | `integer` | 438,424 | 0 | 0.00% | `1`, `6`, `2` |
| 7 | `activity_type` | `string` | 438,424 | 0 | 0.00% | `oucontent`, `homepage`, `forumng` |

### P19: Wikimedia Pageviews (`P19.csv`)

- **ขนาดไฟล์:** 231.72 MB (231,717,177 bytes) | **ขนาดตาราง:** 4,792,848 แถว × 4 คอลัมน์ | **Encoding:** `utf-8-sig` | **จำนวนแถวใน PDF:** 4,792,848
- ตรงกับ `README_P07-P20.md` (`4,792,848 × 4`), แบ่งเป็น `en` และ `en.m` ณ `2025-01-15T00:00:00Z` และ `12:00:00Z`
- `page_title` พบข้อความ `"NA"`/`"NaN"`/`"null"` จำนวน 8 แถว (ซึ่งอาจเป็นชื่อบทความ Wikipedia จริง เช่นหน้า `NA` หรือ `Null` — หากโหลดด้วย Pandas ควรปิด `na_filter=False` หรือกำหนด `keep_default_na=False`)

| # | ชื่อคอลัมน์ | ชนิดข้อมูล (Inferred) | Non-Null | Missing (Empty + NA) | % Missing | ตัวอย่างค่า |
| ---: | --- | --- | ---: | ---: | ---: | --- |
| 1 | `hour_ending_utc` | `datetime/date` | 4,792,848 | 0 | 0.00% | `2025-01-15T00:00:00Z`, `2025-01-15T12:00:00Z` |
| 2 | `project` | `string` | 4,792,848 | 0 | 0.00% | `en`, `en.m` |
| 3 | `page_title` | `string` | 4,792,840 | 8 (NA) | 0.00% | `!`, `!PAUS3`, `!_(Cláudia_Pascoal_album)` |
| 4 | `pageviews` | `integer` | 4,792,848 | 0 | 0.00% | `1`, `2`, `4` |

### P20: UCI Census-Income (KDD) (`P20.csv`)

- **ขนาดไฟล์:** 143.50 MB (143,497,009 bytes) | **ขนาดตาราง:** 299,285 แถว × 42 คอลัมน์ | **Encoding:** `utf-8-sig` | **จำนวนแถวใน PDF:** 299,285
- **จุดที่ไม่ตรงกันระหว่างเอกสาร:** ไฟล์จริง `P20.csv` (299,285 × 42) ตรงกับ `skill59-practice-index.pdf` (`UCI Census-Income (KDD)` 299,285 เรคอร์ด) แต่ใน `README_P07-P20.md` ยังระบุข้อมูลเดิมเป็น `USPTO PatentsView (ยังไม่มี)`
- `hispanic_origin` มี `"NA"` 1,279 แถว (0.43%) และอีกหลายคอลัมน์ (เช่น `migration_msa`, `migration_region`, `migration_within_region`, `migration_sunbelt`, `mother_birth_country`, `birth_country`) ใช้เครื่องหมาย **`?`** แทนค่าไม่ทราบ

| # | ชื่อคอลัมน์ | ชนิดข้อมูล (Inferred) | Non-Null | Missing (Empty + NA) | % Missing | ตัวอย่างค่า |
| ---: | --- | --- | ---: | ---: | ---: | --- |
| 1 | `age` | `integer` | 299,285 | 0 | 0.00% | `73`, `58`, `18` |
| 2 | `class_of_worker` | `string` | 299,285 | 0 | 0.00% | `Not in universe`, `Self-employed-not incorporated`, `Private` |
| 3 | `detailed_industry_recode` | `integer` | 299,285 | 0 | 0.00% | `0`, `4`, `40` |
| 4 | `detailed_occupation_recode` | `integer` | 299,285 | 0 | 0.00% | `0`, `34`, `10` |
| 5 | `education` | `string` | 299,285 | 0 | 0.00% | `High school graduate`, `Some college but no degree`, `10th grade` |
| 6 | `wage_per_hour` | `integer` | 299,285 | 0 | 0.00% | `0`, `1200`, `876` |
| 7 | `school_enrollment` | `string` | 299,285 | 0 | 0.00% | `Not in universe`, `High school`, `College or university` |
| 8 | `marital_status` | `string` | 299,285 | 0 | 0.00% | `Widowed`, `Divorced`, `Never married` |
| 9 | `major_industry` | `string` | 299,285 | 0 | 0.00% | `Not in universe or children`, `Construction`, `Entertainment` |
| 10 | `major_occupation` | `string` | 299,285 | 0 | 0.00% | `Not in universe`, `Precision production craft & repair`, `Professional specialty` |
| 11 | `race` | `string` | 299,285 | 0 | 0.00% | `White`, `Asian or Pacific Islander`, `Amer Indian Aleut or Eskimo` |
| 12 | `hispanic_origin` | `string` | 298,006 | 1,279 (NA) | 0.43% | `All other`, `Do not know`, `Central or South American` |
| 13 | `sex` | `string` | 299,285 | 0 | 0.00% | `Female`, `Male` |
| 14 | `labor_union_member` | `string` | 299,285 | 0 | 0.00% | `Not in universe`, `No`, `Yes` |
| 15 | `reason_for_unemployment` | `string` | 299,285 | 0 | 0.00% | `Not in universe`, `Job loser - on layoff`, `Other job loser` |
| 16 | `employment_status` | `string` | 299,285 | 0 | 0.00% | `Not in labor force`, `Children or Armed Forces`, `Full-time schedules` |
| 17 | `capital_gains` | `integer` | 299,285 | 0 | 0.00% | `0`, `5178`, `991` |
| 18 | `capital_losses` | `integer` | 299,285 | 0 | 0.00% | `0`, `1590`, `1977` |
| 19 | `stock_dividends` | `integer` | 299,285 | 0 | 0.00% | `0`, `6000`, `100` |
| 20 | `tax_filer_status` | `string` | 299,285 | 0 | 0.00% | `Nonfiler`, `Head of household`, `Joint both under 65` |
| 21 | `previous_region` | `string` | 299,285 | 0 | 0.00% | `Not in universe`, `South`, `Northeast` |
| 22 | `previous_state` | `string` | 299,285 | 0 | 0.00% | `Not in universe`, `Arkansas`, `Utah` |
| 23 | `household_family_status` | `string` | 299,285 | 0 | 0.00% | `Other Rel 18+ ever marr not in subfamily`, `Householder`, `Child 18+ never marr Not in a subfamily` |
| 24 | `household_summary` | `string` | 299,285 | 0 | 0.00% | `Other relative of householder`, `Householder`, `Child 18 or older` |
| 25 | `instance_weight` | `float` | 299,285 | 0 | 0.00% | `1700.09`, `1053.55`, `991.95` |
| 26 | `migration_msa` | `string` | 299,285 | 0 | 0.00% | `?`, `MSA to MSA`, `Nonmover` |
| 27 | `migration_region` | `string` | 299,285 | 0 | 0.00% | `?`, `Same county`, `Nonmover` |
| 28 | `migration_within_region` | `string` | 299,285 | 0 | 0.00% | `?`, `Same county`, `Nonmover` |
| 29 | `same_house_one_year_ago` | `string` | 299,285 | 0 | 0.00% | `Not in universe under 1 year old`, `No`, `Yes` |
| 30 | `migration_sunbelt` | `string` | 299,285 | 0 | 0.00% | `?`, `Yes`, `Not in universe` |
| 31 | `persons_worked_for_employer` | `integer` | 299,285 | 0 | 0.00% | `0`, `1`, `6` |
| 32 | `family_members_under_18` | `string` | 299,285 | 0 | 0.00% | `Not in universe`, `Both parents present`, `Mother only present` |
| 33 | `father_birth_country` | `string` | 299,285 | 0 | 0.00% | `United-States`, `Vietnam`, `Philippines` |
| 34 | `mother_birth_country` | `string` | 299,285 | 0 | 0.00% | `United-States`, `Vietnam`, `?` |
| 35 | `birth_country` | `string` | 299,285 | 0 | 0.00% | `United-States`, `Vietnam`, `?` |
| 36 | `citizenship` | `string` | 299,285 | 0 | 0.00% | `Native- Born in the United States`, `Foreign born- Not a citizen of U S`, `Foreign born- U S citizen by naturaliza...` |
| 37 | `self_employment_code` | `integer` | 299,285 | 0 | 0.00% | `0`, `2`, `1` |
| 38 | `veterans_questionnaire` | `string` | 299,285 | 0 | 0.00% | `Not in universe`, `No`, `Yes` |
| 39 | `veterans_benefits` | `integer` | 299,285 | 0 | 0.00% | `2`, `0`, `1` |
| 40 | `weeks_worked` | `integer` | 299,285 | 0 | 0.00% | `0`, `52`, `30` |
| 41 | `survey_year` | `integer` | 299,285 | 0 | 0.00% | `95`, `94` |
| 42 | `income_bracket` | `string` | 299,285 | 0 | 0.00% | `- 50000.`, `50000+.` |
