"""Pre-compute lightweight, 100%-row-accurate JSON payloads for the Vercel dashboard.

Streams every cleaned CSV in C:\\Ai udon\\data_cleaned (P01.csv-P20.csv),
combines post-clean column statistics with domain-specific analytical
aggregations, and outputs:
  - public/data/overview.json
  - public/data/datasets/P01.json ... P20.json
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import time
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor, as_completed

csv.field_size_limit(min(sys.maxsize, 2**31 - 1))

DEFAULT_CLEAN_DIR = r"C:\Ai udon\data_cleaned"
DEFAULT_OUT_DIR = r"C:\Ai udon\public\data"
IO_BUFFER_BYTES = 4 * 1024 * 1024

DATASET_CATALOG = {
    "P01.csv": {
        "code": "P01",
        "name": "UCI Online Retail",
        "domain": "ค้าปลีกออนไลน์",
        "source_url": "https://archive.ics.uci.edu/dataset/352/online+retail",
        "pdf_rows": "541,909",
        "scope": "สหราชอาณาจักร | ธ.ค. 2010–ธ.ค. 2011",
        "cautions": [
            "ไฟล์ต้นฉบับเป็น .xlsx; หลังคลีนแปลง InvoiceDate เป็น ISO-8601 และแก้ float noise ของ UnitPrice แล้ว",
            "InvoiceNo ที่ขึ้นต้นด้วย 'C' คือรายการยกเลิก/คืนสินค้า (Quantity ติดลบ)",
            "CustomerID มีค่าว่าง 135,080 แถว (24.93%) ไม่ควรลบแถวทิ้งเมื่อคำนวณยอดขายรวม",
        ],
    },
    "P02.csv": {
        "code": "P02",
        "name": "HM Land Registry Price Paid Data",
        "domain": "อสังหาริมทรัพย์",
        "source_url": "https://www.gov.uk/government/statistical-data-sets/price-paid-data-downloads",
        "pdf_rows": "932,974",
        "scope": "อังกฤษและเวลส์ | ชุดรายปี 2024",
        "cautions": [
            "ไฟล์ต้นฉบับไม่มีแถวหัวตาราง (Headerless CSV); ไฟล์คลีนเติมชื่อคอลัมน์มาตรฐาน 16 คอลัมน์ให้แล้ว",
            "ประเภทอสังหาฯ: D=Detached, S=Semi-Detached, T=Terraced, F=Flat/Maisonette, O=Other",
            "col_09 (saon) และ col_11 (locality) มีค่าว่างสูงเป็นปกติตามโครงสร้างที่อยู่ UK",
        ],
    },
    "P03.csv": {
        "code": "P03",
        "name": "USDA FoodData Central: Branded Foods",
        "domain": "อาหารและโภชนาการ",
        "source_url": "https://fdc.nal.usda.gov/download-datasets.html",
        "pdf_rows": "2,010,212",
        "scope": "รุ่น ต.ค. 2026 | เน้นน้ำตาลและโซเดียม",
        "cautions": [
            "ค่าน้ำตาล (total_sugar_g_per_100) และโซเดียม (sodium_mg_per_100) มีค่าว่างตามฉลากสินค้าที่ไม่ครบ",
            "แปลง literal 'NA' ใน brand เป็นค่าว่างมาตรฐานแล้ว (461 เซลล์)",
        ],
    },
    "P04.csv": {
        "code": "P04",
        "name": "CFPB Consumer Complaint Database",
        "domain": "การเงินและข้อร้องเรียน",
        "source_url": "https://www.consumerfinance.gov/data-research/consumer-complaints/",
        "pdf_rows": "ตามตัวกรอง",
        "scope": "สหรัฐฯ | เลือกช่วงเวลาและประเภทบริการ",
        "cautions": [
            "ชุดข้อมูลขนาดใหญ่ที่สุด (19,988,450 แถว × 15 คอลัมน์, 6.07 GB)",
            "Tags ว่าง 95.73% และ Company public response ว่าง 44.45%; ZIP code บางส่วนถูกปกปิดเป็น XX",
            "ชุด export นี้ไม่รวมข้อความบรรยายคำร้อง (Consumer complaint narrative)",
        ],
    },
    "P05.csv": {
        "code": "P05",
        "name": "Eurostat Comext (DS-045409)",
        "domain": "การค้าระหว่างประเทศ",
        "source_url": "https://ec.europa.eu/eurostat/comext/newxtweb/",
        "pdf_rows": "ตามตัวกรอง",
        "scope": "สหภาพยุโรป | เลือกประเทศ สินค้า และเดือน",
        "cautions": [
            "ไฟล์ตัวอย่างมี 112 แถว (Annual 2025, product=TOTAL, VALUE_IN_EUROS)",
            "ไฟล์ต้นฉบับมีคอลัมน์ TIME_PERIOD ซ้ำ 2 คอลัมน์; ไฟล์คลีนแก้คอลัมน์ที่ 17 เป็น TIME_PERIOD_LABEL แล้ว",
        ],
    },
    "P06.csv": {
        "code": "P06",
        "name": "FAOSTAT: Crops and Livestock Products",
        "domain": "เกษตรและปศุสัตว์",
        "source_url": "https://www.fao.org/faostat/en/#data/QCL",
        "pdf_rows": "4,209,110",
        "scope": "หลายประเทศ | 1961–2024",
        "cautions": [
            "ไฟล์คลีนถอดเครื่องหมาย ' หน้า Area Code (M49) และ Item Code (CPC) แล้ว โดยคงเลข 0 นำหน้าไว้",
            "Value มีหน่วยผสมตาม Element (Area harvested=ha, Yield=kg/ha, Production=t) ห้ามรวมข้าม Element",
        ],
    },
    "P07.csv": {
        "code": "P07",
        "name": "NYC 311 Service Requests",
        "domain": "บริการสาธารณะ",
        "source_url": "https://data.cityofnewyork.us/d/erm2-nwe9/",
        "pdf_rows": "224,888",
        "scope": "นิวยอร์ก | 1–19 ม.ค. 2025",
        "cautions": [
            "หนึ่งแถวต่อ 1 คำร้องตาม created_date; ตัดที่อยู่และพิกัดละเอียดแล้ว",
            "closed_date ที่ว่าง (1,710 แถว) หมายถึงคำร้องที่ยังไม่ปิด ณ วันที่ดึงข้อมูล",
        ],
    },
    "P08.csv": {
        "code": "P08",
        "name": "BTS On-Time Performance",
        "domain": "การบินและความตรงเวลา",
        "source_url": "https://transtats.bts.gov/TableInfo.asp?QO_fu146_anzr=b0-gvzr&V0s1_b0yB=D&gnoyr_VQ=FGJ",
        "pdf_rows": "539,747",
        "scope": "เที่ยวบินสหรัฐฯ | ม.ค. 2025",
        "cautions": [
            "ควรแยกเที่ยวบิน Cancelled (1.00) และ Diverted (1.00) ก่อนคำนวณค่าเฉลี่ย Delay",
            "คอลัมน์สาเหตุดีเลย์ (CarrierDelay–LateAircraftDelay) มีข้อมูลเฉพาะเที่ยวบินที่เข้าข่ายดีเลย์",
        ],
    },
    "P09.csv": {
        "code": "P09",
        "name": "NYC TLC Yellow Taxi Trip Records",
        "domain": "การเดินทางในเมือง",
        "source_url": "https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page",
        "pdf_rows": "443,698",
        "scope": "แท็กซี่เหลืองนิวยอร์ก | 1–5 ม.ค. 2025",
        "cautions": [
            "หน่วยระยะทาง (trip_distance) เป็นไมล์; ค่าโดยสาร/ค่าธรรมเนียมบางแถวติดลบจากรายการปรับปรุง",
            "passenger_count และค่าธรรมเนียมบางส่วนว่างพร้อมกัน 31,110 แถว (7.01%)",
        ],
    },
    "P10.csv": {
        "code": "P10",
        "name": "Seoul Ttareungi",
        "domain": "จักรยานสาธารณะ",
        "source_url": "https://data.seoul.go.kr/dataList/OA-15182/F/1/datasetView.do",
        "pdf_rows": "327,599",
        "scope": "โซล | พ.ค.–ก.ค. 2016",
        "cautions": [
            "ไม่มีค่าว่างเลย (0%); ชื่อสถานีเป็นภาษาเกาหลี (UTF-8)",
            "รหัสสถานี (00209) มีเลข 0 นำหน้า ควรอ่านเป็น string เสมอ",
        ],
    },
    "P11.csv": {
        "code": "P11",
        "name": "Great Britain Road Safety: STATS19",
        "domain": "ความปลอดภัยทางถนน",
        "source_url": "https://www.gov.uk/government/statistical-data-sets/road-safety-open-data",
        "pdf_rows": "311,189",
        "scope": "เหตุชนบนถนนในบริเตนใหญ่ | 2022–2024",
        "cautions": [
            "หนึ่งแถวต่อ 1 เหตุชน (collision_severity: 1=Fatal, 2=Serious, 3=Slight)",
            "รหัส -1 ในหลายคอลัมน์เป็นรหัสมาตรฐาน STATS19 หมายถึงข้อมูลขาด/ไม่ทราบ (คงไว้ตามเดิม)",
        ],
    },
    "P12.csv": {
        "code": "P12",
        "name": "U.S. Census LODES",
        "domain": "แรงงานและการเดินทาง",
        "source_url": "https://lehd.ces.census.gov/data/lehd-code-samples/sections/lodes.html",
        "pdf_rows": "703,750",
        "scope": "การเดินทางภายในรัฐไอดาโฮ | 2023",
        "cautions": [
            "หนึ่งแถวต่อคู่พื้นที่บ้าน–ที่ทำงาน (h_geocode, w_geocode) ในรัฐ Idaho ปี 2023 (JT00 all jobs)",
            "ใช้ผลรวม S000 สำหรับจำนวนงานทั้งหมด; รหัสพื้นที่และ FIPS ควรอ่านเป็นข้อความ",
        ],
    },
    "P13.csv": {
        "code": "P13",
        "name": "UCI Beijing Multi-Site Air Quality",
        "domain": "คุณภาพอากาศ",
        "source_url": "https://archive.ics.uci.edu/dataset/501/beijing+multi+site+air+quality+data",
        "pdf_rows": "420,768",
        "scope": "ปักกิ่ง | 12 สถานี | มี.ค. 2013–ก.พ. 2017",
        "cautions": [
            "หนึ่งแถวต่อ 1 สถานีต่อ 1 ชั่วโมง; ไฟล์คลีนแปลง literal 'NA' ใน 12 คอลัมน์เป็นช่องว่างแล้ว",
            "CO มีค่าขาดหายสูงสุด 4.92% (20,701 แถว); ใบอนุญาต CC BY 4.0",
        ],
    },
    "P14.csv": {
        "code": "P14",
        "name": "NOAA Storm Events",
        "domain": "สภาพอากาศรุนแรง",
        "source_url": "https://www.ncei.noaa.gov/pub/data/swdi/stormevents/csvfiles/",
        "pdf_rows": "337,640",
        "scope": "สหรัฐฯ | 2020–2024",
        "cautions": [
            "หนึ่งแถวต่อ 1 เหตุการณ์ (EVENT_ID) ไม่ใช่ 1 EPISODE_ID (หนึ่ง Episode มีได้หลาย Event)",
            "DAMAGE_PROPERTY และ DAMAGE_CROPS เก็บตัวอักษรต่อท้ายหน่วย (K/M/B) ต้องแปลงก่อนคำนวณมูลค่า",
        ],
    },
    "P15.csv": {
        "code": "P15",
        "name": "London Smart Meter Energy",
        "domain": "การใช้พลังงานไฟฟ้า",
        "source_url": "https://data.london.gov.uk/dataset/smartmeter-energy-consumption-data-in-london-households-vqm0d",
        "pdf_rows": "983,825",
        "scope": "ลอนดอน | 29 ครัวเรือน | 2011–2014",
        "cautions": [
            "ทุกครัวเรือนในชุดย่อยนี้เป็น Standard tariff (Std); หน่วยเป็น kWh ต่อครึ่งชั่วโมง",
            "คงเวลาและคีย์เวลาซ้ำที่มีในต้นทางตาม README_P07-P20.md",
        ],
    },
    "P16.csv": {
        "code": "P16",
        "name": "UCI Covertype",
        "domain": "ป่าไม้และภูมิประเทศ",
        "source_url": "https://archive.ics.uci.edu/dataset/31/covertype",
        "pdf_rows": "581,012",
        "scope": "พื้นที่ป่าในรัฐโคโลราโด | ชุดเต็ม",
        "cautions": [
            "55 คอลัมน์ตัวเลขล้วน ไม่มีค่าว่าง (0%): 10 ภูมิประเทศ + 4 Wilderness Area + 40 Soil Type + cover_type (1–7)",
            "ใบอนุญาต CC BY 4.0 (Blackard, Jock และ Dean)",
        ],
    },
    "P17.csv": {
        "code": "P17",
        "name": "NYC Street Tree Census",
        "domain": "สิ่งแวดล้อมเมือง",
        "source_url": "https://data.cityofnewyork.us/Environment/2015-Street-Tree-Census-Tree-Data/uvpi-gqnh/about_data",
        "pdf_rows": "683,788",
        "scope": "ต้นไม้ริมถนนนิวยอร์ก | สำรวจปี 2015",
        "cautions": [
            "เก็บรวมต้นไม้ที่มีชีวิต (Alive), ตาย (Dead), และตอไม้ (Stump)",
            "ค่า 'None' ใน guards/steward เป็นหมวดหมู่จริง (ไม่มีอุปกรณ์/ผู้ดูแล) ไม่ใช่ค่าว่าง",
        ],
    },
    "P18.csv": {
        "code": "P18",
        "name": "Open University Learning Analytics",
        "domain": "การเรียนรู้ออนไลน์",
        "source_url": "https://archive.ics.uci.edu/dataset/349/open+university+learning+analytics+dataset",
        "pdf_rows": "438,424",
        "scope": "กิจกรรมผู้เรียนในรายวิชา BBB | รอบ 2014J",
        "cautions": [
            "หนึ่งแถวคือผลรวมคลิกรายวันต่อผู้เรียนและสื่อ (sum_click); date นับวันเทียบวันเปิดเรียน (ติดลบได้)",
            "ใช้รหัสนิรนามทั้งหมด; ใบอนุญาต CC BY 4.0",
        ],
    },
    "P19.csv": {
        "code": "P19",
        "name": "Wikimedia Pageviews",
        "domain": "สื่อดิจิทัลและยอดเข้าชม",
        "source_url": "https://dumps.wikimedia.org/other/pageviews/readme.html",
        "pdf_rows": "4,792,848",
        "scope": "ภาษาอังกฤษ | 2 ช่วงรายชั่วโมง | 15 ม.ค. 2025",
        "cautions": [
            "รวมเฉพาะชั่วโมงสิ้นสุด 00:00 และ 12:00 UTC วันที่ 15 ม.ค. 2025 (en และ en.m) ไม่ใช่ผลรวมตลอดวัน",
            "pageviews คือยอดเข้าชม ไม่ใช่จำนวนผู้ใช้งานไม่ซ้ำ; ชื่อหน้า 'NA'/'NaN'/'null' ถูกรักษาไว้เป็นชื่อบทความจริง",
        ],
    },
    "P20.csv": {
        "code": "P20",
        "name": "UCI Census-Income (KDD)",
        "domain": "ประชากร แรงงาน และรายได้",
        "source_url": "https://archive.ics.uci.edu/dataset/117/census+income+kdd",
        "pdf_rows": "299,285",
        "scope": "สำรวจประชากรสหรัฐฯ | 1994–1995",
        "cautions": [
            "ตรงกับ skill59-practice-index.pdf (ฉบับ 20 ธ.ค. 2569) แต่ README_P07-P20.md เดิมยังลงไว้เป็น USPTO PatentsView",
            "ไฟล์คลีนแปลงทั้ง 'NA' (1,279 เซลล์) และ '?' (624,096 เซลล์) เป็นช่องว่างมาตรฐานแล้ว",
        ],
    },
}


def safe_float(v: str) -> float | None:
    if not v:
        return None
    try:
        return float(v)
    except ValueError:
        return None


def safe_int(v: str) -> int | None:
    if not v:
        return None
    try:
        return int(v)
    except ValueError:
        return None


def top_items(counter: Counter, n: int = 12) -> tuple[list[str], list]:
    items = counter.most_common(n)
    return [k for k, _ in items], [round(v, 2) if isinstance(v, float) else v for k, v in items]


# --- Per-dataset streaming aggregators ---

def make_p01_agg():
    rev_month = defaultdict(float)
    ord_month = Counter()
    rev_country = defaultdict(float)
    total_rev = 0.0
    neg_qty = 0

    def step(r):
        nonlocal total_rev, neg_qty
        qty = safe_float(r[3]) or 0.0
        price = safe_float(r[5]) or 0.0
        rev = qty * price
        total_rev += rev
        if qty < 0:
            neg_qty += 1
        ym = r[4][:7]
        if ym:
            rev_month[ym] += rev
            ord_month[ym] += 1
        c = r[7] or "Unknown"
        rev_country[c] += rev

    def finish():
        months = sorted(rev_month.keys())
        c_top = sorted(rev_country.items(), key=lambda x: x[1], reverse=True)[:10]
        return {
            "highlights": [
                {"label": "รายได้สุทธิรวม (GBP)", "value": f"£{total_rev:,.0f}"},
                {"label": "จำนวนประเทศ", "value": f"{len(rev_country):,}"},
                {"label": "รายการ Qty ติดลบ (คืน/ยกเลิก)", "value": f"{neg_qty:,}"},
            ],
            "charts": [
                {
                    "id": "p01_monthly",
                    "title": "รายได้สุทธิและจำนวนรายการรายเดือน (ธ.ค. 2010 – ธ.ค. 2011)",
                    "subtitle": "คำนวณจาก Quantity × UnitPrice ทุกเรคอร์ด (541,909 แถว)",
                    "type": "barLine",
                    "categories": months,
                    "series": [
                        {"name": "รายได้ (GBP)", "type": "bar", "data": [round(rev_month[m], 2) for m in months]},
                        {"name": "จำนวนรายการ", "type": "line", "yAxisIndex": 1, "data": [ord_month[m] for m in months]},
                    ],
                },
                {
                    "id": "p01_country",
                    "title": "Top 10 ประเทศที่มีรายได้สุทธิสูงสุด (GBP)",
                    "subtitle": "UK ครองสัดส่วนใหญ่ที่สุดของยอดขายออนไลน์ทั้งหมด",
                    "type": "horizontalBar",
                    "categories": [k for k, _ in reversed(c_top)],
                    "series": [{"name": "รายได้ (GBP)", "data": [round(v, 2) for _, v in reversed(c_top)]}],
                },
            ],
        }

    return step, finish


def make_p02_agg():
    prop_labels = {
        "D": "Detached (บ้านเดี่ยว)",
        "S": "Semi-Detached (บ้านแฝด)",
        "T": "Terraced (ทาวน์เฮาส์)",
        "F": "Flat / Maisonette (ห้องชุด)",
        "O": "Other (อื่นๆ)",
    }
    type_cnt = Counter()
    type_sum = defaultdict(float)
    month_cnt = Counter()
    month_sum = defaultdict(float)
    total_val = 0.0

    def step(r):
        nonlocal total_val
        p = safe_float(r[1]) or 0.0
        total_val += p
        pt = r[4] or "O"
        type_cnt[pt] += 1
        type_sum[pt] += p
        ym = r[2][:7]
        if ym:
            month_cnt[ym] += 1
            month_sum[ym] += p

    def finish():
        pts = sorted(type_cnt.keys(), key=lambda k: type_cnt[k], reverse=True)
        months = sorted(month_cnt.keys())
        avg_all = total_val / max(1, sum(type_cnt.values()))
        return {
            "highlights": [
                {"label": "ราคาซื้อขายเฉลี่ย", "value": f"£{avg_all:,.0f}"},
                {"label": "มูลค่าซื้อขายรวม", "value": f"£{total_val / 1e9:,.2f}B"},
                {"label": "ช่วงเดือนในข้อมูล", "value": f"{months[0]} ถึง {months[-1]}"},
            ],
            "charts": [
                {
                    "id": "p02_prop_type",
                    "title": "จำนวนธุรกรรมและราคาเฉลี่ยตามประเภทอสังหาริมทรัพย์",
                    "subtitle": "คำนวณครบ 932,974 ธุรกรรมในอังกฤษและเวลส์",
                    "type": "barLine",
                    "categories": [prop_labels.get(k, k) for k in pts],
                    "series": [
                        {"name": "จำนวนธุรกรรม", "type": "bar", "data": [type_cnt[k] for k in pts]},
                        {"name": "ราคาเฉลี่ย (GBP)", "type": "line", "yAxisIndex": 1, "data": [round(type_sum[k] / type_cnt[k], 0) for k in pts]},
                    ],
                },
                {
                    "id": "p02_monthly",
                    "title": "ปริมาณธุรกรรมซื้อขายรายเดือน (ปี 2024)",
                    "subtitle": "นับตาม date_of_transfer",
                    "type": "line",
                    "categories": months,
                    "series": [{"name": "จำนวนธุรกรรม", "data": [month_cnt[m] for m in months]}],
                },
            ],
        }

    return step, finish


def make_p03_agg():
    cat_cnt = Counter()
    sugar_sum = defaultdict(float)
    sugar_cnt = Counter()
    sodium_sum = defaultdict(float)
    sodium_cnt = Counter()
    country_cnt = Counter()

    def step(r):
        cat = r[3] or "(ไม่ระบุหมวดหมู่)"
        cat_cnt[cat] += 1
        country_cnt[r[4] or "(ไม่ระบุ)"] += 1
        sg = safe_float(r[6])
        if sg is not None:
            sugar_sum[cat] += sg
            sugar_cnt[cat] += 1
        sd = safe_float(r[7])
        if sd is not None:
            sodium_sum[cat] += sd
            sodium_cnt[cat] += 1

    def finish():
        top_cats = [k for k, _ in cat_cnt.most_common(12)]
        top_c_rev = list(reversed(top_cats))
        c_names, c_vals = top_items(country_cnt, 6)
        return {
            "highlights": [
                {"label": "จำนวนหมวดหมู่อาหาร", "value": f"{len(cat_cnt):,}"},
                {"label": "มีข้อมูลน้ำตาล/100g", "value": f"{sum(sugar_cnt.values()):,}"},
                {"label": "มีข้อมูลโซเดียม/100g", "value": f"{sum(sodium_cnt.values()):,}"},
            ],
            "charts": [
                {
                    "id": "p03_top_cat",
                    "title": "Top 12 หมวดหมู่อาหารที่มีรายการสินค้ามากที่สุด",
                    "subtitle": "จำนวนผลิตภัณฑ์จาก 2,010,212 รายการ",
                    "type": "horizontalBar",
                    "categories": top_c_rev,
                    "series": [{"name": "จำนวนสินค้า", "data": [cat_cnt[k] for k in top_c_rev]}],
                },
                {
                    "id": "p03_nutrition",
                    "title": "ค่าเฉลี่ยน้ำตาล (g/100) และโซเดียม (mg/100) ใน Top 12 หมวดหมู่",
                    "subtitle": "คำนวณจากรายการที่มีค่าโภชนาการจริง (ไม่รวมค่าว่าง)",
                    "type": "barLine",
                    "categories": top_cats,
                    "series": [
                        {
                            "name": "น้ำตาลเฉลี่ย (g/100)",
                            "type": "bar",
                            "data": [round(sugar_sum[k] / sugar_cnt[k], 2) if sugar_cnt[k] else 0 for k in top_cats],
                        },
                        {
                            "name": "โซเดียมเฉลี่ย (mg/100)",
                            "type": "line",
                            "yAxisIndex": 1,
                            "data": [round(sodium_sum[k] / sodium_cnt[k], 1) if sodium_cnt[k] else 0 for k in top_cats],
                        },
                    ],
                },
                {
                    "id": "p03_country",
                    "title": "สัดส่วนประเทศตลาดหลัก (market_country)",
                    "subtitle": "Top 6 ประเทศในชุดข้อมูล",
                    "type": "pie",
                    "categories": c_names,
                    "series": [{"name": "จำนวนสินค้า", "data": c_vals}],
                },
            ],
        }

    return step, finish


def make_p04_agg():
    year_cnt = Counter()
    prod_cnt = Counter()
    comp_cnt = Counter()
    timely_cnt = Counter()

    def step(r):
        y = r[0][:4]
        if y:
            year_cnt[y] += 1
        prod_cnt[r[1] or "(ไม่ระบุ)"] += 1
        comp_cnt[r[6] or "(ไม่ระบุ)"] += 1
        timely_cnt[r[13] or "(ไม่ระบุ)"] += 1

    def finish():
        years = sorted(year_cnt.keys())
        p_top = list(reversed(prod_cnt.most_common(10)))
        c_top = list(reversed(comp_cnt.most_common(10)))
        yes_n = timely_cnt.get("Yes", 0)
        tot_n = sum(timely_cnt.values())
        return {
            "highlights": [
                {"label": "ช่วงปีที่รับเรื่อง", "value": f"{years[0]}–{years[-1]}"},
                {"label": "จำนวนบริษัทที่ถูกร้องเรียน", "value": f"{len(comp_cnt):,}"},
                {"label": "อัตราตอบกลับทันเวลา (Timely)", "value": f"{yes_n / max(1, tot_n) * 100:.2f}%"},
            ],
            "charts": [
                {
                    "id": "p04_yearly",
                    "title": "จำนวนข้อร้องเรียนรายปี (Date received) — รวม 19,988,450 เรื่อง",
                    "subtitle": "คำนวณครบ 100% จากไฟล์ 6.07 GB",
                    "type": "line",
                    "categories": years,
                    "series": [{"name": "จำนวนข้อร้องเรียน", "data": [year_cnt[y] for y in years]}],
                },
                {
                    "id": "p04_products",
                    "title": "Top 10 ประเภทผลิตภัณฑ์ที่ถูกร้องเรียนมากที่สุด",
                    "subtitle": "จัดอันดับจาก Product ทั้งหมด",
                    "type": "horizontalBar",
                    "categories": [k for k, _ in p_top],
                    "series": [{"name": "จำนวนเรื่อง", "data": [v for _, v in p_top]}],
                },
                {
                    "id": "p04_companies",
                    "title": "Top 10 บริษัท/สถาบันการเงินที่ถูกร้องเรียนสูงสุด",
                    "subtitle": "จัดอันดับจาก Company ทั้งหมด",
                    "type": "horizontalBar",
                    "categories": [k for k, _ in c_top],
                    "series": [{"name": "จำนวนเรื่อง", "data": [v for _, v in c_top]}],
                },
            ],
        }

    return step, finish


def make_p05_agg():
    # r[6]=REPORTER, r[8]=PARTNER, r[12]=FLOW (IMPORT/EXPORT), r[17]=OBS_VALUE
    by_reporter = defaultdict(lambda: {"IMPORT": 0.0, "EXPORT": 0.0})
    by_partner_flow = Counter()

    def step(r):
        rep = r[6]
        partner = r[8]
        flow = r[12]
        val = safe_float(r[17]) or 0.0
        by_reporter[rep][flow] += val
        by_partner_flow[f"{partner} · {flow}"] += val

    def finish():
        top_reps = sorted(
            by_reporter.items(),
            key=lambda x: x[1]["IMPORT"] + x[1]["EXPORT"],
            reverse=True,
        )[:15]
        rep_names = [k for k, _ in top_reps]
        pf_names = sorted(by_partner_flow.keys())
        return {
            "highlights": [
                {"label": "จำนวนประเทศผู้รายงาน (EU)", "value": f"{len(by_reporter)}"},
                {"label": "มูลค่านำเข้ารวม (EUR)", "value": f"€{sum(v['IMPORT'] for v in by_reporter.values()) / 1e12:.2f}T"},
                {"label": "มูลค่าส่งออกรวม (EUR)", "value": f"€{sum(v['EXPORT'] for v in by_reporter.values()) / 1e12:.2f}T"},
            ],
            "charts": [
                {
                    "id": "p05_reporters",
                    "title": "Top 15 ประเทศ EU ที่มีมูลค่าการค้ารวมสูงสุด (EUR, ปี 2025)",
                    "subtitle": "เปรียบเทียบมูลค่า IMPORT vs EXPORT (Extra + Intra EU27)",
                    "type": "groupedBar",
                    "categories": rep_names,
                    "series": [
                        {"name": "IMPORT (EUR)", "data": [round(by_reporter[k]["IMPORT"] / 1e9, 2) for k in rep_names]},
                        {"name": "EXPORT (EUR)", "data": [round(by_reporter[k]["EXPORT"] / 1e9, 2) for k in rep_names]},
                    ],
                },
                {
                    "id": "p05_partner_flow",
                    "title": "สัดส่วนมูลค่าการค้า Extra-EU27 vs Intra-EU27 (พันล้าน EUR)",
                    "subtitle": "แยกตามคู่ค้าและทิศทางการค้า",
                    "type": "pie",
                    "categories": pf_names,
                    "series": [{"name": "พันล้าน EUR", "data": [round(by_partner_flow[k] / 1e9, 2) for k in pf_names]}],
                },
            ],
        }

    return step, finish


def make_p06_agg():
    # r[2]=Area, r[5]=Item, r[7]=Element, r[9]=Year, r[11]=Value
    year_cnt = Counter()
    elem_cnt = Counter()
    item_prod = defaultdict(float)
    area_cnt = Counter()

    def step(r):
        year_cnt[r[9]] += 1
        elem = r[7]
        elem_cnt[elem] += 1
        area_cnt[r[2]] += 1
        if elem == "Production":
            val = safe_float(r[11])
            if val is not None:
                item_prod[r[5]] += val

    def finish():
        years = sorted(year_cnt.keys())
        e_names, e_vals = top_items(elem_cnt, 10)
        p_top = sorted(item_prod.items(), key=lambda x: x[1], reverse=True)[:12]
        p_rev = list(reversed(p_top))
        return {
            "highlights": [
                {"label": "ช่วงปีข้อมูล", "value": f"{years[0]}–{years[-1]}"},
                {"label": "จำนวนพื้นที่/ประเทศ", "value": f"{len(area_cnt):,}"},
                {"label": "จำนวนชนิดผลผลิต (Production)", "value": f"{len(item_prod):,}"},
            ],
            "charts": [
                {
                    "id": "p06_years",
                    "title": "จำนวนเรคอร์ดรายปีใน FAOSTAT (1961–2024)",
                    "subtitle": "ครอบคลุม 4,209,110 เรคอร์ดทั่วโลก",
                    "type": "line",
                    "categories": years,
                    "series": [{"name": "จำนวนเรคอร์ด", "data": [year_cnt[y] for y in years]}],
                },
                {
                    "id": "p06_top_items",
                    "title": "Top 12 ผลผลิตเกษตรที่มีปริมาณรวมสะสมสูงสุด (หน่วย: ล้านตัน)",
                    "subtitle": "คัดเฉพาะ Element = Production (1961–2024)",
                    "type": "horizontalBar",
                    "categories": [k for k, _ in p_rev],
                    "series": [{"name": "ล้านตัน", "data": [round(v / 1e6, 2) for _, v in p_rev]}],
                },
                {
                    "id": "p06_elements",
                    "title": "สัดส่วนตัวชี้วัด (Element) ในชุดข้อมูล",
                    "subtitle": "แยกตาม Area harvested, Yield, Production ฯลฯ",
                    "type": "pie",
                    "categories": e_names,
                    "series": [{"name": "จำนวนเรคอร์ด", "data": e_vals}],
                },
            ],
        }

    return step, finish


def make_p07_agg():
    day_cnt = Counter()
    comp_cnt = Counter()
    borough_status = defaultdict(Counter)

    def step(r):
        day = r[1][:10]
        if day:
            day_cnt[day] += 1
        comp_cnt[r[4] or "(ไม่ระบุ)"] += 1
        b = r[8] or "Unspecified"
        st = r[9] or "Unknown"
        borough_status[b][st] += 1

    def finish():
        days = sorted(day_cnt.keys())
        c_top = list(reversed(comp_cnt.most_common(12)))
        boroughs = sorted(borough_status.keys(), key=lambda k: sum(borough_status[k].values()), reverse=True)
        return {
            "highlights": [
                {"label": "ช่วงวันที่สร้างคำร้อง", "value": f"{days[0]} ถึง {days[-1]}"},
                {"label": "จำนวนประเภทคำร้อง", "value": f"{len(comp_cnt):,}"},
                {"label": "อัตราคำร้องที่ปิดแล้ว (Closed)", "value": f"{sum(borough_status[b]['Closed'] for b in boroughs) / 224888 * 100:.2f}%"},
            ],
            "charts": [
                {
                    "id": "p07_daily",
                    "title": "จำนวนคำร้อง NYC 311 รายวัน (1–19 ม.ค. 2025)",
                    "subtitle": "นับตาม created_date ทั้งหมด 224,888 คำร้อง",
                    "type": "line",
                    "categories": days,
                    "series": [{"name": "จำนวนคำร้อง", "data": [day_cnt[d] for d in days]}],
                },
                {
                    "id": "p07_types",
                    "title": "Top 12 ประเภทคำร้อง (complaint_type)",
                    "subtitle": "กลุ่มความร้อน/น้ำร้อน และเสียงรบกวนครองสัดส่วนสูงสุด",
                    "type": "horizontalBar",
                    "categories": [k for k, _ in c_top],
                    "series": [{"name": "จำนวนคำร้อง", "data": [v for _, v in c_top]}],
                },
                {
                    "id": "p07_borough",
                    "title": "คำร้องแยกตามเขต (Borough) และสถานะ",
                    "subtitle": "เปรียบเทียบ Closed vs สถานะอื่น",
                    "type": "stackedBar",
                    "categories": boroughs,
                    "series": [
                        {"name": "Closed", "data": [borough_status[b]["Closed"] for b in boroughs]},
                        {"name": "Open / In Progress / อื่นๆ", "data": [sum(v for k, v in borough_status[b].items() if k != "Closed") for b in boroughs]},
                    ],
                },
            ],
        }

    return step, finish


def make_p08_agg():
    # r[1]=Reporting_Airline, r[10]=DepDelay, r[12]=ArrDelay, r[13]=Cancelled, r[15]=Diverted, r[18..22]=causes
    air_tot = Counter()
    air_cancel = Counter()
    air_arr_del15 = Counter()
    cause_sum = [0.0] * 5
    cause_cnt = 0

    def step(r):
        nonlocal cause_cnt
        al = r[1]
        air_tot[al] += 1
        if safe_float(r[13]) == 1.0:
            air_cancel[al] += 1
        arr = safe_float(r[12])
        if arr is not None and arr >= 15.0:
            air_arr_del15[al] += 1
        if r[18]:
            cause_cnt += 1
            for idx in range(5):
                cause_sum[idx] += safe_float(r[18 + idx]) or 0.0

    def finish():
        top_al = [k for k, _ in air_tot.most_common(12)]
        causes = ["CarrierDelay", "WeatherDelay", "NASDelay", "SecurityDelay", "LateAircraftDelay"]
        return {
            "highlights": [
                {"label": "จำนวนสายการบิน", "value": f"{len(air_tot)}"},
                {"label": "เที่ยวบินยกเลิกทั้งหมด", "value": f"{sum(air_cancel.values()):,} ({sum(air_cancel.values())/539747*100:.2f}%)"},
                {"label": "เที่ยวบินดีเลย์ขาเข้า >= 15 นาที", "value": f"{sum(air_arr_del15.values()):,}"},
            ],
            "charts": [
                {
                    "id": "p08_airlines",
                    "title": "Top 12 สายการบิน: เที่ยวบินทั้งหมด vs ดีเลย์ >=15 นาที vs ยกเลิก",
                    "subtitle": "ข้อมูลเที่ยวบินสหรัฐฯ เดือน ม.ค. 2025 (539,747 เที่ยวบิน)",
                    "type": "stackedBar",
                    "categories": top_al,
                    "series": [
                        {"name": "ปกติ / ดีเลย์ <15 นาที", "data": [air_tot[k] - air_arr_del15[k] - air_cancel[k] for k in top_al]},
                        {"name": "ดีเลย์ >= 15 นาที", "data": [air_arr_del15[k] for k in top_al]},
                        {"name": "ยกเลิก (Cancelled)", "data": [air_cancel[k] for k in top_al]},
                    ],
                },
                {
                    "id": "p08_causes",
                    "title": "ค่าเฉลี่ยนาทีดีเลย์แยกตามสาเหตุ (ในกลุ่ม 98,130 เที่ยวบินที่ระบุสาเหตุ)",
                    "subtitle": "LateAircraftDelay และ CarrierDelay เป็นสาเหตุหลัก",
                    "type": "bar",
                    "categories": causes,
                    "series": [{"name": "นาทีเฉลี่ย", "data": [round(s / max(1, cause_cnt), 2) for s in cause_sum]}],
                },
            ],
        }

    return step, finish


def make_p09_agg():
    hour_cnt = Counter()
    day_cnt = Counter()
    pay_cnt = Counter()
    pay_labels = {
        "0": "Flex Fare / Unknown",
        "1": "Credit Card",
        "2": "Cash",
        "3": "No Charge",
        "4": "Dispute",
        "5": "Unknown",
    }
    total_fare = 0.0
    total_dist = 0.0

    def step(r):
        nonlocal total_fare, total_dist
        dt = r[1]
        if len(dt) >= 13:
            day_cnt[dt[:10]] += 1
            hour_cnt[dt[11:13]] += 1
        pay_cnt[pay_labels.get(r[8], f"Code {r[8]}")] += 1
        total_dist += safe_float(r[4]) or 0.0
        total_fare += safe_float(r[15]) or 0.0

    def finish():
        hours = [f"{h:02d}:00" for h in range(24)]
        days = sorted(day_cnt.keys())
        p_names, p_vals = top_items(pay_cnt, 6)
        return {
            "highlights": [
                {"label": "ระยะทางเฉลี่ยต่อเที่ยว", "value": f"{total_dist / 443698:.2f} ไมล์"},
                {"label": "ยอดชำระรวมเฉลี่ยต่อเที่ยว", "value": f"${total_fare / 443698:.2f}"},
                {"label": "จำนวนวันครอบคลุม", "value": f"{len(days)} วัน"},
            ],
            "charts": [
                {
                    "id": "p09_hourly",
                    "title": "ปริมาณเที่ยวแท็กซี่รายชั่วโมง (00:00–23:00 น.)",
                    "subtitle": "รวม 443,698 เที่ยว (1–5 ม.ค. 2025)",
                    "type": "line",
                    "categories": hours,
                    "series": [{"name": "จำนวนเที่ยว", "data": [hour_cnt[f"{h:02d}"] for h in range(24)]}],
                },
                {
                    "id": "p09_payment",
                    "title": "สัดส่วนช่องทางการชำระเงิน (payment_type)",
                    "subtitle": "Credit Card ครองสัดส่วนหลัก",
                    "type": "pie",
                    "categories": p_names,
                    "series": [{"name": "จำนวนเที่ยว", "data": p_vals}],
                },
            ],
        }

    return step, finish


def make_p10_agg():
    day_cnt = Counter()
    st_cnt = Counter()
    dur_sum = 0.0
    dist_sum = 0.0

    def step(r):
        nonlocal dur_sum, dist_sum
        day_cnt[r[0][:10]] += 1
        st_cnt[r[2]] += 1
        dur_sum += safe_float(r[6]) or 0.0
        dist_sum += safe_float(r[7]) or 0.0

    def finish():
        days = sorted(day_cnt.keys())
        st_top = list(reversed(st_cnt.most_common(12)))
        return {
            "highlights": [
                {"label": "ระยะเวลาเช่าเฉลี่ย", "value": f"{dur_sum / 327599:.1f} นาที"},
                {"label": "ระยะทางเฉลี่ยต่อเที่ยว", "value": f"{dist_sum / 327599 / 1000:.2f} กม."},
                {"label": "จำนวนสถานีต้นทาง", "value": f"{len(st_cnt):,}"},
            ],
            "charts": [
                {
                    "id": "p10_daily",
                    "title": "ปริมาณการเช่าจักรยาน Seoul Ttareungi รายวัน (พ.ค.–ก.ค. 2016)",
                    "subtitle": "ทั้งหมด 327,599 เที่ยวเช่า",
                    "type": "line",
                    "categories": days,
                    "series": [{"name": "จำนวนเที่ยวเช่า", "data": [day_cnt[d] for d in days]}],
                },
                {
                    "id": "p10_stations",
                    "title": "Top 12 สถานีต้นทางที่มีการเช่ามากที่สุด",
                    "subtitle": "ชื่อสถานีภาษาเกาหลีตามข้อมูลทางการ Seoul Open Data",
                    "type": "horizontalBar",
                    "categories": [k for k, _ in st_top],
                    "series": [{"name": "จำนวนครั้งที่เช่า", "data": [v for _, v in st_top]}],
                },
            ],
        }

    return step, finish


def make_p11_agg():
    # r[1]=collision_year, r[3]=collision_severity (1,2,3), r[5]=number_of_casualties, r[25]=light_conditions
    yr_sev = defaultdict(Counter)
    light_cnt = Counter()
    total_cas = 0
    light_map = {
        "1": "Daylight (กลางวัน)",
        "4": "Darkness - lights lit",
        "5": "Darkness - lights unlit",
        "6": "Darkness - no lighting",
        "7": "Darkness - lighting unknown",
        "-1": "Data missing (-1)",
    }

    def step(r):
        nonlocal total_cas
        yr_sev[r[1]][r[3]] += 1
        total_cas += safe_int(r[5]) or 0
        light_cnt[light_map.get(r[25], f"Code {r[25]}")] += 1

    def finish():
        years = sorted(yr_sev.keys())
        l_names, l_vals = top_items(light_cnt, 6)
        return {
            "highlights": [
                {"label": "ผู้บาดเจ็บ/เสียชีวิตรวม", "value": f"{total_cas:,} คน"},
                {"label": "เหตุชนร้ายแรงถึงชีวิต (Fatal)", "value": f"{sum(yr_sev[y]['1'] for y in years):,} เหตุ"},
                {"label": "ช่วงปีข้อมูล", "value": f"{years[0]}–{years[-1]}"},
            ],
            "charts": [
                {
                    "id": "p11_yearly_sev",
                    "title": "เหตุชนบนถนนในบริเตนใหญ่รายปี แยกตามระดับความรุนแรง (2022–2024)",
                    "subtitle": "Severity: 1=Fatal, 2=Serious, 3=Slight (311,189 เหตุ)",
                    "type": "stackedBar",
                    "categories": years,
                    "series": [
                        {"name": "Slight (3)", "data": [yr_sev[y]["3"] for y in years]},
                        {"name": "Serious (2)", "data": [yr_sev[y]["2"] for y in years]},
                        {"name": "Fatal (1)", "data": [yr_sev[y]["1"] for y in years]},
                    ],
                },
                {
                    "id": "p11_light",
                    "title": "สัดส่วนเหตุชนตามสภาพแสง (light_conditions)",
                    "subtitle": "Daylight เทียบกับช่วงมืด",
                    "type": "pie",
                    "categories": l_names,
                    "series": [{"name": "จำนวนเหตุชน", "data": l_vals}],
                },
            ],
        }

    return step, finish


def make_p12_agg():
    # r[2]=S000, r[3..5]=SA01..03, r[6..8]=SE01..03, r[14]=home_county_fips, r[15]=work_county_fips
    work_jobs = Counter()
    seg = [0] * 6  # SA01, SA02, SA03, SE01, SE02, SE03
    total_jobs = 0

    def step(r):
        nonlocal total_jobs
        s0 = safe_int(r[2]) or 0
        total_jobs += s0
        work_jobs[r[15]] += s0
        for i in range(6):
            seg[i] += safe_int(r[3 + i]) or 0

    def finish():
        w_top = list(reversed(work_jobs.most_common(12)))
        return {
            "highlights": [
                {"label": "ผลรวมงานทั้งหมด (S000)", "value": f"{total_jobs:,} งาน"},
                {"label": "จำนวนเขต FIPS ที่ทำงาน", "value": f"{len(work_jobs)} Counties"},
                {"label": "คู่จุดบ้าน–ที่ทำงาน (OD Pairs)", "value": "703,750 คู่"},
            ],
            "charts": [
                {
                    "id": "p12_counties",
                    "title": "Top 12 เทศมณฑลปลายทางที่ทำงานในรัฐไอดาโฮ (work_county_fips)",
                    "subtitle": "ผลรวมจำนวนงาน S000 (16001 = Ada County / Boise)",
                    "type": "horizontalBar",
                    "categories": [f"FIPS {k}" for k, _ in w_top],
                    "series": [{"name": "จำนวนงาน (S000)", "data": [v for _, v in w_top]}],
                },
                {
                    "id": "p12_segments",
                    "title": "โครงสร้างแรงงานตามช่วงอายุ (SA) และระดับรายได้ (SE)",
                    "subtitle": "SA01<=29, SA02 30-54, SA03>=55 | SE01<=$1250, SE02 1251-3333, SE03>$3333/ด.",
                    "type": "bar",
                    "categories": ["Age <=29 (SA01)", "Age 30-54 (SA02)", "Age >=55 (SA03)", "Earn <=$1250 (SE01)", "Earn $1251-3333 (SE02)", "Earn >$3333 (SE03)"],
                    "series": [{"name": "จำนวนงาน", "data": seg}],
                },
            ],
        }

    return step, finish


def make_p13_agg():
    # r[0]=year, r[4]=PM2.5, r[5]=PM10, r[16]=station
    st_pm25 = defaultdict(float)
    st_pm25_n = Counter()
    st_pm10 = defaultdict(float)
    st_pm10_n = Counter()
    ym_pm25 = defaultdict(float)
    ym_pm25_n = Counter()

    def step(r):
        st = r[16]
        ym = f"{r[0]}-{int(r[1]):02d}"
        pm25 = safe_float(r[4])
        pm10 = safe_float(r[5])
        if pm25 is not None:
            st_pm25[st] += pm25
            st_pm25_n[st] += 1
            ym_pm25[ym] += pm25
            ym_pm25_n[ym] += 1
        if pm10 is not None:
            st_pm10[st] += pm10
            st_pm10_n[st] += 1

    def finish():
        stations = sorted(st_pm25.keys())
        months = sorted(ym_pm25.keys())
        avg_all = sum(st_pm25.values()) / max(1, sum(st_pm25_n.values()))
        return {
            "highlights": [
                {"label": "ค่าเฉลี่ย PM2.5 รวมทุกสถานี", "value": f"{avg_all:.1f} µg/m³"},
                {"label": "จำนวนสถานีตรวจวัด", "value": f"{len(stations)} สถานี"},
                {"label": "ช่วงเวลาตรวจวัด", "value": f"{months[0]} ถึง {months[-1]}"},
            ],
            "charts": [
                {
                    "id": "p13_stations",
                    "title": "ค่าเฉลี่ย PM2.5 และ PM10 รายสถานีในปักกิ่ง (12 สถานี)",
                    "subtitle": "คำนวณจากชั่วโมงที่มีค่าตรวจวัดจริง (2013–2017)",
                    "type": "groupedBar",
                    "categories": stations,
                    "series": [
                        {"name": "PM2.5 เฉลี่ย", "data": [round(st_pm25[s] / st_pm25_n[s], 1) for s in stations]},
                        {"name": "PM10 เฉลี่ย", "data": [round(st_pm10[s] / st_pm10_n[s], 1) for s in stations]},
                    ],
                },
                {
                    "id": "p13_trend",
                    "title": "แนวโน้มค่าเฉลี่ย PM2.5 รายเดือน (มี.ค. 2013 – ก.พ. 2017)",
                    "subtitle": "สะท้อนฤดูกาลฝุ่น PM2.5 ในช่วงฤดูหนาวของปักกิ่ง",
                    "type": "line",
                    "categories": months,
                    "series": [{"name": "PM2.5 เฉลี่ย (µg/m³)", "data": [round(ym_pm25[m] / ym_pm25_n[m], 1) for m in months]}],
                },
            ],
        }

    return step, finish


def make_p14_agg():
    # r[4]=YEAR, r[6]=EVENT_TYPE, r[7]=STATE, r[13..16]=injuries/deaths
    yr_cnt = Counter()
    ev_cnt = Counter()
    st_cnt = Counter()
    inj = 0
    deaths = 0

    def step(r):
        nonlocal inj, deaths
        yr_cnt[r[4]] += 1
        ev_cnt[r[6]] += 1
        st_cnt[r[7]] += 1
        inj += (safe_int(r[13]) or 0) + (safe_int(r[14]) or 0)
        deaths += (safe_int(r[15]) or 0) + (safe_int(r[16]) or 0)

    def finish():
        years = sorted(yr_cnt.keys())
        ev_top = list(reversed(ev_cnt.most_common(12)))
        st_top = list(reversed(st_cnt.most_common(10)))
        return {
            "highlights": [
                {"label": "เหตุการณ์ทั้งหมด (2020–2024)", "value": "337,640"},
                {"label": "ผู้บาดเจ็บรวม (Direct+Indirect)", "value": f"{inj:,} คน"},
                {"label": "ผู้เสียชีวิตรวม (Direct+Indirect)", "value": f"{deaths:,} คน"},
            ],
            "charts": [
                {
                    "id": "p14_types",
                    "title": "Top 12 ประเภทภัยพิบัติ/สภาพอากาศรุนแรง (2020–2024)",
                    "subtitle": "Thunderstorm Wind, Hail และ Flash Flood พบบ่อยที่สุด",
                    "type": "horizontalBar",
                    "categories": [k for k, _ in ev_top],
                    "series": [{"name": "จำนวนเหตุการณ์", "data": [v for _, v in ev_top]}],
                },
                {
                    "id": "p14_yearly",
                    "title": "จำนวนเหตุการณ์พายุและสภาพอากาศรุนแรงรายปี (2020–2024)",
                    "subtitle": "แยกตามปีที่เกิดเหตุ",
                    "type": "bar",
                    "categories": years,
                    "series": [{"name": "จำนวนเหตุการณ์", "data": [yr_cnt[y] for y in years]}],
                },
                {
                    "id": "p14_states",
                    "title": "Top 10 รัฐในสหรัฐฯ ที่เกิดเหตุการณ์มากที่สุด",
                    "subtitle": "จัดอันดับจาก STATE",
                    "type": "horizontalBar",
                    "categories": [k for k, _ in st_top],
                    "series": [{"name": "จำนวนเหตุการณ์", "data": [v for _, v in st_top]}],
                },
            ],
        }

    return step, finish


def make_p15_agg():
    # r[0]=household_id, r[2]=timestamp, r[3]=consumption_kwh_per_half_hour
    ym_kwh = defaultdict(float)
    ym_cnt = Counter()
    hh_kwh = defaultdict(float)
    total_kwh = 0.0

    def step(r):
        nonlocal total_kwh
        val = safe_float(r[3])
        if val is None:
            return
        total_kwh += val
        ym = r[2][:7]
        if ym:
            ym_kwh[ym] += val
            ym_cnt[ym] += 1
        hh_kwh[r[0]] += val

    def finish():
        months = sorted(ym_kwh.keys())
        hh_top = sorted(hh_kwh.items(), key=lambda x: x[1], reverse=True)
        return {
            "highlights": [
                {"label": "พลังงานไฟฟ้ารวม 29 ครัวเรือน", "value": f"{total_kwh:,.0f} kWh"},
                {"label": "ค่าเฉลี่ยต่อครึ่งชั่วโมง", "value": f"{total_kwh / 983796:.3f} kWh"},
                {"label": "จำนวนครัวเรือน", "value": f"{len(hh_kwh)} หลัง (Std tariff)"},
            ],
            "charts": [
                {
                    "id": "p15_monthly",
                    "title": "ค่าเฉลี่ยการใช้ไฟต่อครึ่งชั่วโมง (kWh) รายเดือน (2011–2014)",
                    "subtitle": "เห็นความเปลี่ยนแปลงตามฤดูกาลของกรุงลอนดอนชัดเจน",
                    "type": "line",
                    "categories": months,
                    "series": [{"name": "เฉลี่ย kWh/30 นาที", "data": [round(ym_kwh[m] / ym_cnt[m], 4) for m in months]}],
                },
                {
                    "id": "p15_households",
                    "title": "การใช้ไฟฟ้าสะสมของทั้ง 29 ครัวเรือน (kWh)",
                    "subtitle": "เรียงจากมากไปน้อย",
                    "type": "bar",
                    "categories": [k for k, _ in hh_top],
                    "series": [{"name": "kWh สะสม", "data": [round(v, 1) for _, v in hh_top]}],
                },
            ],
        }

    return step, finish


def make_p16_agg():
    # r[0]=elevation, r[10..13]=wilderness_area_1..4, r[54]=cover_type
    cov_names = {
        "1": "1: Spruce/Fir",
        "2": "2: Lodgepole Pine",
        "3": "3: Ponderosa Pine",
        "4": "4: Cottonwood/Willow",
        "5": "5: Aspen",
        "6": "6: Douglas-fir",
        "7": "7: Krummholz",
    }
    cov_cnt = Counter()
    cov_elev = defaultdict(float)
    wild_cnt = [0] * 4

    def step(r):
        ct = r[54]
        cov_cnt[ct] += 1
        cov_elev[ct] += safe_float(r[0]) or 0.0
        for i in range(4):
            if r[10 + i] == "1":
                wild_cnt[i] += 1

    def finish():
        cts = sorted(cov_cnt.keys())
        return {
            "highlights": [
                {"label": "จำนวนชนิดป่า (Cover Types)", "value": "7 ประเภท"},
                {"label": "ความสูงเฉลี่ยรวม", "value": f"{sum(cov_elev.values()) / 581012:,.0f} ม."},
                {"label": "ค่าว่างทั้งหมด", "value": "0% (ครบสมบูรณ์)"},
            ],
            "charts": [
                {
                    "id": "p16_cover",
                    "title": "จำนวนพื้นที่และความสูงเฉลี่ยแยกตามประเภทป่า (cover_type 1–7)",
                    "subtitle": "Lodgepole Pine (2) และ Spruce/Fir (1) รวมกันกว่า 85%",
                    "type": "barLine",
                    "categories": [cov_names.get(c, c) for c in cts],
                    "series": [
                        {"name": "จำนวนแปลงสำรวจ", "type": "bar", "data": [cov_cnt[c] for c in cts]},
                        {"name": "ความสูงเฉลี่ย (ม.)", "type": "line", "yAxisIndex": 1, "data": [round(cov_elev[c] / cov_cnt[c], 0) for c in cts]},
                    ],
                },
                {
                    "id": "p16_wilderness",
                    "title": "สัดส่วนเขตพื้นที่ป่า (Wilderness Area 1–4)",
                    "subtitle": "แปลงข้อมูลจาก One-Hot 4 คอลัมน์",
                    "type": "pie",
                    "categories": ["Rawah (Area 1)", "Neota (Area 2)", "Comanche Peak (Area 3)", "Cache la Poudre (Area 4)"],
                    "series": [{"name": "จำนวนแปลง", "data": wild_cnt}],
                },
            ],
        }

    return step, finish


def make_p17_agg():
    # r[5]=status, r[6]=health, r[8]=spc_common, r[14]=boroname
    status_cnt = Counter()
    health_cnt = Counter()
    boro_cnt = Counter()
    spc_cnt = Counter()

    def step(r):
        status_cnt[r[5] or "(ว่าง)"] += 1
        health_cnt[r[6] or "(ไม่ระบุ/Dead/Stump)"] += 1
        boro_cnt[r[14] or "(ไม่ระบุ)"] += 1
        if r[8]:
            spc_cnt[r[8]] += 1

    def finish():
        s_names, s_vals = top_items(status_cnt, 5)
        b_names, b_vals = top_items(boro_cnt, 5)
        sp_top = list(reversed(spc_cnt.most_common(12)))
        return {
            "highlights": [
                {"label": "ต้นไม้ที่มีชีวิต (Alive)", "value": f"{status_cnt['Alive']:,} ({status_cnt['Alive']/683788*100:.1f}%)"},
                {"label": "จำนวนสายพันธุ์ต้นไม้", "value": f"{len(spc_cnt):,} ชนิด"},
                {"label": "เขตที่มีต้นไม้มากที่สุด", "value": b_names[0]},
            ],
            "charts": [
                {
                    "id": "p17_species",
                    "title": "Top 12 ชนิดพันธุ์ต้นไม้ริมถนนนิวยอร์ก (spc_common)",
                    "subtitle": "London planetree และ Honeylocust พบมากที่สุด",
                    "type": "horizontalBar",
                    "categories": [k for k, _ in sp_top],
                    "series": [{"name": "จำนวนต้น", "data": [v for _, v in sp_top]}],
                },
                {
                    "id": "p17_borough",
                    "title": "จำนวนต้นไม้แยกตามเขต (Borough)",
                    "subtitle": "รวม 683,788 ระเบียนจากการสำรวจปี 2015",
                    "type": "bar",
                    "categories": b_names,
                    "series": [{"name": "จำนวนต้น", "data": b_vals}],
                },
                {
                    "id": "p17_status",
                    "title": "สัดส่วนสถานะต้นไม้ (Alive / Dead / Stump)",
                    "subtitle": "เก็บครบทุกระเบียนไม่คัดเฉพาะต้นไม้มีชีวิต",
                    "type": "pie",
                    "categories": s_names,
                    "series": [{"name": "จำนวนระเบียน", "data": s_vals}],
                },
            ],
        }

    return step, finish


def make_p18_agg():
    # r[2]=id_student, r[4]=date, r[5]=sum_click, r[6]=activity_type
    act_clicks = Counter()
    day_clicks = Counter()
    students = set()
    total_clicks = 0

    def step(r):
        nonlocal total_clicks
        clicks = safe_int(r[5]) or 0
        total_clicks += clicks
        act_clicks[r[6]] += clicks
        d = safe_int(r[4])
        if d is not None:
            day_clicks[d] += clicks
        students.add(r[2])

    def finish():
        a_top = list(reversed(act_clicks.most_common(15)))
        days = sorted(day_clicks.keys())
        return {
            "highlights": [
                {"label": "จำนวนคลิกรวม (sum_click)", "value": f"{total_clicks:,} คลิก"},
                {"label": "จำนวนผู้เรียนไม่ซ้ำ", "value": f"{len(students):,} คน"},
                {"label": "ช่วงวันเทียบวันเปิดคอร์ส", "value": f"วันที่ {days[0]} ถึง {days[-1]}"},
            ],
            "charts": [
                {
                    "id": "p18_activity",
                    "title": "ยอดคลิกรวมแยกตามประเภทสื่อการเรียนรู้ (activity_type)",
                    "subtitle": "โมดูล BBB รอบ 2014J",
                    "type": "horizontalBar",
                    "categories": [k for k, _ in a_top],
                    "series": [{"name": "ผลรวม sum_click", "data": [v for _, v in a_top]}],
                },
                {
                    "id": "p18_timeline",
                    "title": "แนวโน้มกิจกรรมการเรียนรายวันเทียบวันเปิดรอบเรียน (date)",
                    "subtitle": "วันติดลบคือช่วงเข้าดูล่วงหน้าก่อนเปิดเรียนวันแรก (date = 0)",
                    "type": "line",
                    "categories": [str(d) for d in days],
                    "series": [{"name": "ผลรวมคลิกรายวัน", "data": [day_clicks[d] for d in days]}],
                },
            ],
        }

    return step, finish


def make_p19_agg():
    # r[0]=hour_ending_utc, r[1]=project, r[2]=page_title, r[3]=pageviews
    slot_proj = defaultdict(Counter)
    top_pages = Counter()
    total_views = 0

    def step(r):
        nonlocal total_views
        v = safe_int(r[3]) or 0
        total_views += v
        slot_proj[r[0]][r[1]] += v
        top_pages[r[2]] += v

    def finish():
        slots = sorted(slot_proj.keys())
        p_top = list(reversed(top_pages.most_common(15)))
        return {
            "highlights": [
                {"label": "ยอด Pageviews รวม (2 ชม.)", "value": f"{total_views:,}"},
                {"label": "จำนวนหน้าไม่ซ้ำ", "value": f"{len(top_pages):,}"},
                {"label": "สัดส่วน Mobile (en.m)", "value": f"{sum(slot_proj[s]['en.m'] for s in slots) / max(1, total_views) * 100:.1f}%"},
            ],
            "charts": [
                {
                    "id": "p19_slots",
                    "title": "ยอด Pageviews เปรียบเทียบ Desktop (en) vs Mobile (en.m) ณ 00:00 และ 12:00 UTC",
                    "subtitle": "วันที่ 15 ม.ค. 2025 (4,792,848 แถว)",
                    "type": "groupedBar",
                    "categories": slots,
                    "series": [
                        {"name": "en (Desktop)", "data": [slot_proj[s]["en"] for s in slots]},
                        {"name": "en.m (Mobile)", "data": [slot_proj[s]["en.m"] for s in slots]},
                    ],
                },
                {
                    "id": "p19_top_pages",
                    "title": "Top 15 หน้า Wikipedia ยอดเข้าชมสูงสุด (รวม 2 ชั่วโมง)",
                    "subtitle": "รวมทุกโปรเจกต์ (en + en.m)",
                    "type": "horizontalBar",
                    "categories": [k for k, _ in p_top],
                    "series": [{"name": "Pageviews", "data": [v for _, v in p_top]}],
                },
            ],
        }

    return step, finish


def make_p20_agg():
    # r[0]=age, r[4]=education, r[12]=sex, r[41]=income_bracket
    edu_inc = defaultdict(Counter)
    sex_inc = defaultdict(Counter)
    age_buckets = Counter()
    total_high = 0

    def step(r):
        nonlocal total_high
        inc = r[41]
        is_high = "50000+" in inc
        if is_high:
            total_high += 1
        edu_inc[r[4]][inc] += 1
        sex_inc[r[12]][inc] += 1
        age = safe_int(r[0]) or 0
        b = f"{(age // 10) * 10}-{(age // 10) * 10 + 9}"
        age_buckets[b] += 1

    def finish():
        edus = sorted(edu_inc.keys(), key=lambda k: sum(edu_inc[k].values()), reverse=True)[:10]
        edus_rev = list(reversed(edus))
        ages = sorted(age_buckets.keys(), key=lambda k: int(k.split("-")[0]))
        return {
            "highlights": [
                {"label": "กลุ่มรายได้ <= $50,000", "value": f"{299285 - total_high:,} ({(299285-total_high)/299285*100:.2f}%)"},
                {"label": "กลุ่มรายได้ > $50,000", "value": f"{total_high:,} ({total_high/299285*100:.2f}%)"},
                {"label": "ความไม่สมดุลของคลาส", "value": "Imbalanced (~6.2% high)"},
            ],
            "charts": [
                {
                    "id": "p20_edu",
                    "title": "Top 10 ระดับการศึกษา แยกตามกลุ่มรายได้ (<= $50K vs > $50K)",
                    "subtitle": "ข้อมูลสำรวจประชากรสหรัฐฯ ปี 1994–1995 (299,285 คน)",
                    "type": "stackedBar",
                    "categories": edus_rev,
                    "series": [
                        {"name": "<= 50000 (- 50000.)", "data": [edu_inc[e]["- 50000."] for e in edus_rev]},
                        {"name": "> 50000 (50000+.)", "data": [edu_inc[e]["50000+."] for e in edus_rev]},
                    ],
                },
                {
                    "id": "p20_age",
                    "title": "การกระจายตัวของช่วงอายุประชากรในชุดข้อมูล",
                    "subtitle": "แบ่งช่วงละ 10 ปี",
                    "type": "bar",
                    "categories": ages,
                    "series": [{"name": "จำนวนประชากร", "data": [age_buckets[a] for a in ages]}],
                },
            ],
        }

    return step, finish


AGGREGATORS = {
    "P01.csv": make_p01_agg,
    "P02.csv": make_p02_agg,
    "P03.csv": make_p03_agg,
    "P04.csv": make_p04_agg,
    "P05.csv": make_p05_agg,
    "P06.csv": make_p06_agg,
    "P07.csv": make_p07_agg,
    "P08.csv": make_p08_agg,
    "P09.csv": make_p09_agg,
    "P10.csv": make_p10_agg,
    "P11.csv": make_p11_agg,
    "P12.csv": make_p12_agg,
    "P13.csv": make_p13_agg,
    "P14.csv": make_p14_agg,
    "P15.csv": make_p15_agg,
    "P16.csv": make_p16_agg,
    "P17.csv": make_p17_agg,
    "P18.csv": make_p18_agg,
    "P19.csv": make_p19_agg,
    "P20.csv": make_p20_agg,
}


def process_dataset(audit: dict, clean_dir: str, out_dir: str) -> dict:
    """Stream one cleaned CSV to build column schema + domain analytical charts."""
    t0 = time.time()
    fname = audit["output_file"]
    path = os.path.join(clean_dir, fname)
    step_fn, finish_fn = AGGREGATORS[fname]()

    ncols = audit["cols_out"]
    empty_counts = [0] * ncols
    samples: list[list[str]] = [[] for _ in range(ncols)]
    rows = 0

    with open(path, "r", encoding="utf-8", newline="", buffering=IO_BUFFER_BYTES) as fp:
        reader = csv.reader(fp)
        headers = next(reader)
        for row in reader:
            rows += 1
            for i in range(ncols):
                v = row[i]
                if v == "":
                    empty_counts[i] += 1
                elif len(samples[i]) < 3 and v not in samples[i]:
                    samples[i].append(v[:60])
            step_fn(row)

    analytics = finish_fn()
    meta = DATASET_CATALOG[fname]
    columns_schema = [
        {
            "index": i + 1,
            "name": headers[i],
            "non_null": rows - empty_counts[i],
            "missing": empty_counts[i],
            "missing_pct": round(empty_counts[i] / max(1, rows) * 100.0, 2),
            "samples": samples[i],
        }
        for i in range(ncols)
    ]

    dataset_payload = {
        "code": meta["code"],
        "name": meta["name"],
        "domain": meta["domain"],
        "source_url": meta["source_url"],
        "scope": meta["scope"],
        "pdf_rows": meta["pdf_rows"],
        "input_file": audit["input_file"],
        "output_file": fname,
        "input_bytes": audit["input_bytes"],
        "output_bytes": audit["output_bytes"],
        "rows": rows,
        "cols": ncols,
        "malformed_rows": audit["malformed_rows"],
        "cleaning_stats": audit["stats"],
        "header_added": audit["header_added"],
        "header_renamed": audit["header_renamed"],
        "cautions": meta["cautions"],
        "highlights": analytics["highlights"],
        "charts": analytics["charts"],
        "columns": columns_schema,
    }

    ds_dir = os.path.join(out_dir, "datasets")
    os.makedirs(ds_dir, exist_ok=True)
    ds_path = os.path.join(ds_dir, f"{meta['code']}.json")
    with open(ds_path, "w", encoding="utf-8") as fp:
        json.dump(dataset_payload, fp, ensure_ascii=False)

    missing_cols = sum(1 for c in columns_schema if c["missing"] > 0)
    summary_card = {
        "code": meta["code"],
        "name": meta["name"],
        "domain": meta["domain"],
        "source_url": meta["source_url"],
        "scope": meta["scope"],
        "pdf_rows": meta["pdf_rows"],
        "input_file": audit["input_file"],
        "output_file": fname,
        "input_bytes": audit["input_bytes"],
        "output_bytes": audit["output_bytes"],
        "rows": rows,
        "cols": ncols,
        "missing_cols": missing_cols,
        "cleaning_stats": audit["stats"],
        "header_added": audit["header_added"],
        "header_renamed": audit["header_renamed"],
        "verified": audit["verified"],
        "elapsed_sec": round(time.time() - t0, 2),
    }
    return summary_card


def main() -> None:
    parser = argparse.ArgumentParser(description="Build pre-aggregated dashboard JSONs.")
    parser.add_argument("--clean-dir", default=DEFAULT_CLEAN_DIR)
    parser.add_argument("--out-dir", default=DEFAULT_OUT_DIR)
    args = parser.parse_args()

    audit_path = os.path.join(args.clean_dir, "_cleaning_audit.json")
    with open(audit_path, "r", encoding="utf-8") as fp:
        audits = json.load(fp)

    os.makedirs(args.out_dir, exist_ok=True)
    t_start = time.time()

    # Largest files first
    audits_sorted = sorted(audits, key=lambda a: a["output_bytes"], reverse=True)
    cards: dict[str, dict] = {}
    max_workers = min(6, os.cpu_count() or 4)
    with ProcessPoolExecutor(max_workers=max_workers) as pool:
        fut_map = {
            pool.submit(process_dataset, a, args.clean_dir, args.out_dir): a["output_file"]
            for a in audits_sorted
        }
        for fut in as_completed(fut_map):
            card = fut.result()
            cards[card["code"]] = card
            print(
                f"[DONE] {card['code']} ({card['rows']:,} x {card['cols']}) -> "
                f"{card['code']}.json in {card['elapsed_sec']}s",
                flush=True,
            )

    ordered_cards = [cards[k] for k in sorted(cards.keys())]
    domain_stats: dict[str, dict] = {}
    for c in ordered_cards:
        d = domain_stats.setdefault(c["domain"], {"domain": c["domain"], "datasets": 0, "rows": 0, "bytes": 0})
        d["datasets"] += 1
        d["rows"] += c["rows"]
        d["bytes"] += c["output_bytes"]

    overview = {
        "title": "รายการ 59 | ทักษะการวิเคราะห์ข้อมูล ระดับ ปวช.",
        "subtitle": "ดัชนีชุดข้อมูลฝึกซ้อม P01–P20 และผลการวิเคราะห์หลังคลีนข้อมูลแบบไม่ตกหล่น",
        "pdf_updated": "20 ธันวาคม 2569",
        "totals": {
            "datasets": len(ordered_cards),
            "rows_in": sum(a["rows_in"] for a in audits),
            "rows_out": sum(c["rows"] for c in ordered_cards),
            "cols": sum(c["cols"] for c in ordered_cards),
            "input_bytes": sum(c["input_bytes"] for c in ordered_cards),
            "output_bytes": sum(c["output_bytes"] for c in ordered_cards),
            "cells_trimmed": sum(c["cleaning_stats"]["cells_trimmed"] for c in ordered_cards),
            "na_normalized": sum(c["cleaning_stats"]["na_tokens_normalized"] for c in ordered_cards),
            "qmarks_normalized": sum(c["cleaning_stats"]["qmarks_normalized"] for c in ordered_cards),
            "apostrophes_stripped": sum(c["cleaning_stats"]["apostrophes_stripped"] for c in ordered_cards),
            "dates_converted": sum(c["cleaning_stats"]["dates_converted"] for c in ordered_cards),
            "floats_formatted": sum(c["cleaning_stats"]["floats_formatted"] for c in ordered_cards),
        },
        "domains": sorted(domain_stats.values(), key=lambda x: x["rows"], reverse=True),
        "datasets": ordered_cards,
    }

    ov_path = os.path.join(args.out_dir, "overview.json")
    with open(ov_path, "w", encoding="utf-8") as fp:
        json.dump(overview, fp, ensure_ascii=False, indent=2)

    print(f"ALL AGGREGATED in {time.time() - t_start:.2f}s -> {ov_path}", flush=True)


if __name__ == "__main__":
    main()
