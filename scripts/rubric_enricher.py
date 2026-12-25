"""Stratified cross-condition trackers (3.5.2.2.4) & class-balance trackers (3.5.2.1.4) for P01-P20."""

from __future__ import annotations

from collections import Counter, defaultdict


def _sf(v: str) -> float | None:
    if not v:
        return None
    try:
        return float(v)
    except ValueError:
        return None


def make_enricher(fname: str):
    """Return (step_fn, finish_fn) computing stratified comparison & class balance across 100% of rows."""
    # P01: Top Countries x Quarter Net Revenue | Class balance: Country
    if fname == "P01.csv":
        c_rev = defaultdict(lambda: defaultdict(float))
        c_tot = Counter()
        cls = Counter()

        def step(r):
            c = r[7] or "Unknown"
            cls[c] += 1
            qty = _sf(r[3]) or 0.0
            pr = _sf(r[5]) or 0.0
            ym = r[4][:7]
            if len(ym) == 7:
                y, m = ym[:4], int(ym[5:7])
                q = f"{y}-Q{(m - 1)//3 + 1}"
                c_rev[c][q] += qty * pr
                c_tot[c] += 1

        def finish(rows: int):
            top5 = [k for k, _ in c_tot.most_common(5)]
            qs = sorted({q for c in top5 for q in c_rev[c].keys()})
            return {
                "class_balance": _fmt_balance("Country", cls, rows),
                "stratified": {
                    "id": "p01_stratified",
                    "title": "การแบ่งชั้น (Stratified): รายได้สุทธิ (GBP) ตามไตรมาส × Top 5 ประเทศ",
                    "subtitle": "เปรียบเทียบการเปลี่ยนแปลงรายได้ไตรมาสต่อไตรมาสแยกตามตลาดหลัก",
                    "type": "groupedBar",
                    "categories": qs,
                    "series": [{"name": c, "data": [round(c_rev[c][q], 0) for q in qs]} for c in top5],
                    "what": "สหราชอาณาจักรเติบโตก้าวกระโดดใน 2011-Q4 ขณะที่ตลาดยุโรปอย่างเนเธอร์แลนด์และไอร์แลนด์เติบโตสม่ำเสมอทุกไตรมาส",
                    "so_what": "ฤดูกาลขายปลายปีส่งผลรุนแรงในตลาดค้าปลีก UK มากกว่าตลาดค้าส่งยุโรป",
                    "now_what": "แยกวางแผนสต็อกระหว่างตลาด UK (ตามฤดูกาล Q4) และตลาด EU (ฐานลูกค้าส่งประจำ)",
                },
            }

        return step, finish

    # P02: Property Type x Old/New Average Price | Class balance: property_type
    if fname == "P02.csv":
        sums = defaultdict(lambda: defaultdict(float))
        cnts = defaultdict(lambda: defaultdict(int))
        cls = Counter()

        def step(r):
            pt = r[4] or "O"
            on = r[5] or "N"
            cls[pt] += 1
            p = _sf(r[1])
            if p is not None:
                sums[pt][on] += p
                cnts[pt][on] += 1

        def finish(rows: int):
            pts = ["D", "S", "T", "F", "O"]
            labels = {"D": "Detached", "S": "Semi-Detached", "T": "Terraced", "F": "Flat", "O": "Other"}
            return {
                "class_balance": _fmt_balance("property_type", cls, rows),
                "stratified": {
                    "id": "p02_stratified",
                    "title": "การแบ่งชั้น (Stratified): ราคาเฉลี่ย (GBP) ตามประเภทบ้าน × บ้านใหม่/มือสอง",
                    "subtitle": "Y = บ้านสร้างใหม่ (New Build) vs N = บ้านมือสอง (Existing)",
                    "type": "groupedBar",
                    "categories": [labels[k] for k in pts],
                    "series": [
                        {"name": "บ้านใหม่ (Y)", "data": [round(sums[k]["Y"] / max(1, cnts[k]["Y"]), 0) for k in pts]},
                        {"name": "บ้านมือสอง (N)", "data": [round(sums[k]["N"] / max(1, cnts[k]["N"]), 0) for k in pts]},
                    ],
                    "what": "บ้านสร้างใหม่ (Y) ในกลุ่ม Detached, Semi-Detached และ Flat มีราคาเฉลี่ยสูงกว่าบ้านมือสอง (N) ชัดเจน",
                    "so_what": "ความแตกต่างของราคาไม่ได้ขึ้นกับประเภทบ้านอย่างเดียว แต่ขึ้นกับสถานะบ้านใหม่ด้วย",
                    "now_what": "แยกกลุ่ม Old/New เมื่อเปรียบเทียบราคาประเมินอสังหาริมทรัพย์ในเขตเดียวกัน",
                },
            }

        return step, finish

    # P03: Top 6 Categories x Basis (100 g vs 100 mL) Mean Sugar | Class balance: food_category
    if fname == "P03.csv":
        cat_cnt = Counter()
        s_sum = defaultdict(lambda: defaultdict(float))
        s_cnt = defaultdict(lambda: defaultdict(int))

        def step(r):
            cat = r[3] or "(ไม่ระบุ)"
            cat_cnt[cat] += 1
            basis = r[5] or "Other"
            sg = _sf(r[6])
            if sg is not None and basis in ("100 g", "100 mL"):
                s_sum[cat][basis] += sg
                s_cnt[cat][basis] += 1

        def finish(rows: int):
            top6 = [k for k, _ in cat_cnt.most_common(8) if (s_cnt[k]["100 g"] + s_cnt[k]["100 mL"]) > 0][:6]
            return {
                "class_balance": _fmt_balance("food_category", cat_cnt, rows),
                "stratified": {
                    "id": "p03_stratified",
                    "title": "การแบ่งชั้น (Stratified): น้ำตาลเฉลี่ย (g/100) ตามหมวดสินค้า × หน่วยฐาน",
                    "subtitle": "เปรียบเทียบ 100 g (อาหารแข็ง) vs 100 mL (เครื่องดื่ม/ของเหลว)",
                    "type": "groupedBar",
                    "categories": top6,
                    "series": [
                        {"name": "ต่อ 100 g", "data": [round(s_sum[k]["100 g"] / max(1, s_cnt[k]["100 g"]), 2) if s_cnt[k]["100 g"] else 0 for k in top6]},
                        {"name": "ต่อ 100 mL", "data": [round(s_sum[k]["100 mL"] / max(1, s_cnt[k]["100 mL"]), 2) if s_cnt[k]["100 mL"] else 0 for k in top6]},
                    ],
                    "what": "ค่าเฉลี่ยน้ำตาลต่อ 100 g สูงกว่าต่อ 100 mL อย่างมีนัยสำคัญในกลุ่มขนมและอาหารแปรรูป",
                    "so_what": "การรวมสินค้า 100 g กับ 100 mL เข้าด้วยกันโดยไม่แยกหน่วยฐานทำให้เกณฑ์ประเมินน้ำตาลคลาดเคลื่อน",
                    "now_what": "ตั้งเกณฑ์เฝ้าระวังน้ำตาลแยกตามหน่วยฐาน (100 g vs 100 mL) เสมอ",
                },
            }

        return step, finish

    # P04: Top 5 Products x Timely Response? (Yes vs No) | Class balance: Product
    if fname == "P04.csv":
        p_cnt = Counter()
        pt = defaultdict(Counter)

        def step(r):
            p = r[1] or "(ไม่ระบุ)"
            p_cnt[p] += 1
            pt[p][r[13] or "No"] += 1

        def finish(rows: int):
            top5 = [k for k, _ in p_cnt.most_common(5)]
            return {
                "class_balance": _fmt_balance("Product", p_cnt, rows),
                "stratified": {
                    "id": "p04_stratified",
                    "title": "การแบ่งชั้น (Stratified): อัตราตอบกลับทันเวลา (Timely %) × Top 5 ผลิตภัณฑ์",
                    "subtitle": "เปรียบเทียบอัตราการตอบกลับทันเวลาในกลุ่ม 19.98 ล้านข้อร้องเรียน",
                    "type": "bar",
                    "categories": top5,
                    "series": [{"name": "Timely Response (%)", "data": [round(pt[p]["Yes"] / max(1, p_cnt[p]) * 100.0, 2) for p in top5]}],
                    "what": "แม้ทุกผลิตภัณฑ์หลักจะมีอัตราตอบกลับทันเวลาสูงเกิน 95% แต่สัดส่วนความล่าช้าต่างกันตามประเภทผลิตภัณฑ์",
                    "so_what": "กลุ่มผลิตภัณฑ์ที่มีข้อพิพาทซับซ้อน (เช่น Debt/Mortgage) มีโอกาสตอบล่าช้าสูงกว่ากลุ่มรายงานเครดิต",
                    "now_what": "ติดตาม SLA แยกตามประเภทผลิตภัณฑ์แทนการดูค่าเฉลี่ยรวมทั้งองค์กร",
                },
            }

        return step, finish

    # P05: Partner (Extra vs Intra EU27) x Flow (IMPORT vs EXPORT)
    if fname == "P05.csv":
        mat = defaultdict(lambda: defaultdict(float))
        cls = Counter()

        def step(r):
            partner = r[8]
            flow = r[12]
            cls[flow] += 1
            mat[partner][flow] += (_sf(r[17]) or 0.0) / 1e9

        def finish(rows: int):
            partners = sorted(mat.keys())
            return {
                "class_balance": _fmt_balance("FLOW", cls, rows),
                "stratified": {
                    "id": "p05_stratified",
                    "title": "การแบ่งชั้น (Stratified): มูลค่าการค้า (B€) ตามกลุ่มคู่ค้า × ทิศทาง (IMPORT/EXPORT)",
                    "subtitle": "เปรียบเทียบ Extra-EU27 vs Intra-EU27 (ปี 2025)",
                    "type": "groupedBar",
                    "categories": partners,
                    "series": [
                        {"name": "IMPORT (B€)", "data": [round(mat[p]["IMPORT"], 1) for p in partners]},
                        {"name": "EXPORT (B€)", "data": [round(mat[p]["EXPORT"], 1) for p in partners]},
                    ],
                    "what": "Intra-EU27 มีมูลค่าสูงกว่า Extra-EU27 ทั้งฝั่งนำเข้าและส่งออก และกลุ่ม EU เกินดุลส่งออกกับตลาดนอกกลุ่ม",
                    "so_what": "พลวัตการค้าระหว่างในกลุ่มและนอกกลุ่มแตกต่างกันทั้งขนาดและดุลการค้า",
                    "now_what": "แยกรายงานดุลการค้า Extra-EU27 ออกจากการค้าภายในสหภาพยุโรป",
                },
            }

        return step, finish

    # P06: Decade x Element Record Count | Class balance: Element
    if fname == "P06.csv":
        de = defaultdict(Counter)
        cls = Counter()

        def step(r):
            el = r[7]
            cls[el] += 1
            y = int(r[9]) if r[9].isdigit() else 2000
            dec = f"{(y // 10) * 10}s"
            de[dec][el] += 1

        def finish(rows: int):
            decs = sorted(de.keys())
            top_els = [k for k, _ in cls.most_common(3)]
            return {
                "class_balance": _fmt_balance("Element", cls, rows),
                "stratified": {
                    "id": "p06_stratified",
                    "title": "การแบ่งชั้น (Stratified): จำนวนเรคอร์ดตามทศวรรษ × ตัวชี้วัด (Top 3 Elements)",
                    "subtitle": "เปรียบเทียบความหนาแน่นข้อมูลรายทศวรรษ (1960s–2020s)",
                    "type": "groupedBar",
                    "categories": decs,
                    "series": [{"name": el, "data": [de[d][el] for d in decs]} for el in top_els],
                    "what": "จำนวนเรคอร์ดเพิ่มขึ้นหลังปี 1990s จากการแยกประเทศรายงานใหม่ในยุโรปตะวันออก/เอเชียกลาง",
                    "so_what": "โครงสร้างการรายงานเปลี่ยนแปลงตามทศวรรษและตัวชี้วัดต่างกันในแต่ละสินค้า",
                    "now_what": "ปรับฐานรายชื่อประเทศให้คงที่เมื่อวิเคราะห์อนุกรมเวลายาว 1961–2024",
                },
            }

        return step, finish

    # P07: Top 5 Boroughs x Channel Type | Class balance: borough
    if fname == "P07.csv":
        b_cnt = Counter()
        bc = defaultdict(Counter)

        def step(r):
            b = r[8] or "Unspecified"
            ch = r[10] or "OTHER"
            b_cnt[b] += 1
            bc[b][ch] += 1

        def finish(rows: int):
            top5 = [k for k, _ in b_cnt.most_common(5)]
            chs = ["MOBILE", "ONLINE", "PHONE"]
            return {
                "class_balance": _fmt_balance("borough", b_cnt, rows),
                "stratified": {
                    "id": "p07_stratified",
                    "title": "การแบ่งชั้น (Stratified): คำร้อง NYC 311 ตามเขต × ช่องทางการแจ้ง",
                    "subtitle": "MOBILE vs ONLINE vs PHONE ใน 5 เขตหลัก",
                    "type": "groupedBar",
                    "categories": top5,
                    "series": [{"name": ch, "data": [bc[b][ch] for b in top5]} for ch in chs],
                    "what": "ช่องทาง PHONE และ ONLINE เป็นช่องทางหลักในเขต Bronx/Brooklyn ขณะที่ MOBILE สูงในพื้นที่หนาแน่น",
                    "so_what": "พฤติกรรมการแจ้งเรื่องของประชาชนต่างกันในแต่ละเขตของเมือง",
                    "now_what": "ปรับปรุง UX แอปมือถือและระบบตอบรับอัตโนมัติตามเขตที่มีสัดส่วนช่องทางนั้นสูง",
                },
            }

        return step, finish

    # P08: Top 6 Airlines x Distance Tier Delay >=15m Rate (%) | Class balance: Reporting_Airline
    if fname == "P08.csv":
        al_cnt = Counter()
        tot = defaultdict(Counter)
        del15 = defaultdict(Counter)

        def step(r):
            al = r[1]
            al_cnt[al] += 1
            dist = _sf(r[17]) or 0.0
            tier = "Short (<500mi)" if dist < 500 else ("Medium (500-1500)" if dist <= 1500 else "Long (>1500mi)")
            tot[al][tier] += 1
            arr = _sf(r[12])
            if arr is not None and arr >= 15.0:
                del15[al][tier] += 1

        def finish(rows: int):
            top6 = [k for k, _ in al_cnt.most_common(6)]
            tiers = ["Short (<500mi)", "Medium (500-1500)", "Long (>1500mi)"]
            return {
                "class_balance": _fmt_balance("Reporting_Airline", al_cnt, rows),
                "stratified": {
                    "id": "p08_stratified",
                    "title": "การแบ่งชั้น (Stratified): อัตราดีเลย์ >=15 นาที (%) ตามสายการบิน × ระยะทางบิน",
                    "subtitle": "Top 6 สายการบินแยกตามกลุ่มระยะทาง Short / Medium / Long",
                    "type": "groupedBar",
                    "categories": top6,
                    "series": [{"name": tr, "data": [round(del15[a][tr] / max(1, tot[a][tr]) * 100.0, 1) for a in top6]} for tr in tiers],
                    "what": "เที่ยวบินระยะไกล (>1,500 ไมล์) ของหลายสายการบินมีอัตราดีเลย์ต่างจากระยะสั้นอย่างชัดเจน",
                    "so_what": "สายการบินเดียวกันมีประสิทธิภาพตรงเวลาต่างกันตามโครงสร้างระยะทางเส้นทางบิน",
                    "now_what": "เปรียบเทียบ KPI ความตรงเวลาแยกตามระยะทางบินเพื่อให้เป็นธรรมระหว่างสายการบิน",
                },
            }

        return step, finish

    # P09: Time Period (Morning/Afternoon/Evening/Night) x Payment Type (Card vs Cash) Avg Fare | Class balance: payment_type
    if fname == "P09.csv":
        cls = Counter()
        fsum = defaultdict(lambda: defaultdict(float))
        fcnt = defaultdict(lambda: defaultdict(int))

        def step(r):
            pay = "Credit Card" if r[8] == "1" else ("Cash" if r[8] == "2" else "Other")
            cls[pay] += 1
            dt = r[1]
            if len(dt) >= 13:
                h = int(dt[11:13])
                slot = "00-05 ดึก" if h < 6 else ("06-11 เช้า" if h < 12 else ("12-17 บ่าย" if h < 18 else "18-23 ค่ำ"))
                tot = _sf(r[15])
                if tot is not None and pay in ("Credit Card", "Cash"):
                    fsum[slot][pay] += tot
                    fcnt[slot][pay] += 1

        def finish(rows: int):
            slots = ["00-05 ดึก", "06-11 เช้า", "12-17 บ่าย", "18-23 ค่ำ"]
            return {
                "class_balance": _fmt_balance("payment_type", cls, rows),
                "stratified": {
                    "id": "p09_stratified",
                    "title": "การแบ่งชั้น (Stratified): ยอดจ่ายเฉลี่ย (USD) ตามช่วงเวลา × ช่องทางชำระ",
                    "subtitle": "Credit Card vs Cash แบ่งตาม 4 ช่วงเวลาของวัน",
                    "type": "groupedBar",
                    "categories": slots,
                    "series": [
                        {"name": "Credit Card ($)", "data": [round(fsum[s]["Credit Card"] / max(1, fcnt[s]["Credit Card"]), 2) for s in slots]},
                        {"name": "Cash ($)", "data": [round(fsum[s]["Cash"] / max(1, fcnt[s]["Cash"]), 2) for s in slots]},
                    ],
                    "what": "Credit Card มียอดจ่ายเฉลี่ยสูงกว่า Cash ในทุกช่วงเวลา (ส่วนหนึ่งเพราะรวมทิปในระบบ และเที่ยวทางไกลใช้บัตรมากกว่า)",
                    "so_what": "ยอดจ่ายที่เห็นต่างกันระหว่างช่วงเวลาขึ้นอยู่กับทั้งระยะทางและสัดส่วนการจ่ายด้วยบัตรเครดิต",
                    "now_what": "แยกวิเคราะห์ค่าโดยสารล้วน (fare_amount) ออกจาก total_amount เมื่อเทียบคนจ่ายเงินสดกับบัตร",
                },
            }

        return step, finish

    # P10: Month x Weekday vs Weekend Mean Duration | Class balance: rental_station_name
    if fname == "P10.csv":
        import datetime
        cls = Counter()
        dsum = defaultdict(lambda: defaultdict(float))
        dcnt = defaultdict(lambda: defaultdict(int))

        def step(r):
            cls[r[2]] += 1
            ym = r[0][:7]
            dur = _sf(r[6])
            if dur is not None and len(r[0]) >= 10:
                try:
                    wd = datetime.date.fromisoformat(r[0][:10]).weekday()
                    kind = "วันหยุด (Weekend)" if wd >= 5 else "วันทำงาน (Weekday)"
                    dsum[ym][kind] += dur
                    dcnt[ym][kind] += 1
                except ValueError:
                    pass

        def finish(rows: int):
            months = sorted(dsum.keys())
            kinds = ["วันทำงาน (Weekday)", "วันหยุด (Weekend)"]
            return {
                "class_balance": _fmt_balance("rental_station_name", cls, rows),
                "stratified": {
                    "id": "p10_stratified",
                    "title": "การแบ่งชั้น (Stratified): ระยะเวลาเช่าเฉลี่ย (นาที) ตามเดือน × ประเภทวัน",
                    "subtitle": "เปรียบเทียบ Weekday (เดินทางทำงาน) vs Weekend (ปั่นพักผ่อน)",
                    "type": "groupedBar",
                    "categories": months,
                    "series": [{"name": k, "data": [round(dsum[m][k] / max(1, dcnt[m][k]), 1) for m in months]} for k in kinds],
                    "what": "ระยะเวลาเช่าเฉลี่ยในวันหยุด (Weekend) สูงกว่าวันทำงาน (Weekday) ทุกเดือนอย่างสม่ำเสมอ",
                    "so_what": "พฤติกรรมวันทำงานเน้นปั่นเชื่อมต่อรถไฟฟ้า (สั้น–เร็ว) ส่วนวันหยุดเน้นปั่นพักผ่อน (นานขึ้น)",
                    "now_what": "ปรับช่วงเวลาคิดค่าธรรมเนียมและสต็อกจักรยานตามวันธรรมดาเทียบกับวันหยุด",
                },
            }

        return step, finish

    # P11: Light Condition (Daylight vs Darkness) x Urban/Rural Severe Rate (%) | Class balance: collision_severity
    if fname == "P11.csv":
        cls = Counter()
        tot = defaultdict(Counter)
        sev12 = defaultdict(Counter)

        def step(r):
            sev = r[3]
            cls[f"Severity {sev}"] += 1
            lt = "Daylight" if r[25] == "1" else ("Darkness" if r[25] in ("4", "5", "6", "7") else None)
            ur = "Urban (เมือง)" if r[31] == "1" else ("Rural (ชนบท)" if r[31] == "2" else None)
            if lt and ur:
                tot[ur][lt] += 1
                if sev in ("1", "2"):
                    sev12[ur][lt] += 1

        def finish(rows: int):
            areas = ["Urban (เมือง)", "Rural (ชนบท)"]
            lts = ["Daylight", "Darkness"]
            return {
                "class_balance": _fmt_balance("collision_severity", cls, rows),
                "stratified": {
                    "id": "p11_stratified",
                    "title": "การแบ่งชั้น (Stratified): อัตราเหตุรุนแรง Fatal+Serious (%) ตามพื้นที่ × สภาพแสง",
                    "subtitle": "Urban vs Rural แยกตาม Daylight vs Darkness",
                    "type": "groupedBar",
                    "categories": areas,
                    "series": [{"name": lt, "data": [round(sev12[a][lt] / max(1, tot[a][lt]) * 100.0, 1) for a in areas]} for lt in lts],
                    "what": "พื้นที่ Rural (ชนบท) และช่วง Darkness มีสัดส่วนเหตุชนรุนแรง (Fatal+Serious) สูงกว่า Urban ในเวลากลางวัน",
                    "so_what": "แม้จำนวนเหตุในเมืองจะเยอะกว่า แต่ความรุนแรงต่อเหตุพุ่งสูงขึ้นบนถนนชนบทเวลากลางคืน",
                    "now_what": "มุ่งเน้นมาตรการลดความเร็วและไฟส่องสว่างบนทางหลวงชนบทช่วงกลางคืน",
                },
            }

        return step, finish

    # P12: Top 6 Work Counties x Earnings Segment (SE01/SE02/SE03) | Class balance: work_county_fips
    if fname == "P12.csv":
        cls = Counter()
        cs = defaultdict(lambda: [0, 0, 0])

        def step(r):
            wc = r[15]
            s0 = int(r[2]) if r[2] else 0
            cls[f"FIPS {wc}"] += s0
            cs[wc][0] += int(r[6]) if r[6] else 0
            cs[wc][1] += int(r[7]) if r[7] else 0
            cs[wc][2] += int(r[8]) if r[8] else 0

        def finish(rows: int):
            top6 = [k.replace("FIPS ", "") for k, _ in cls.most_common(6)]
            return {
                "class_balance": _fmt_balance("work_county_fips (Jobs)", cls, sum(cls.values())),
                "stratified": {
                    "id": "p12_stratified",
                    "title": "การแบ่งชั้น (Stratified): โครงสร้างค่าจ้าง (SE01/02/03) × Top 6 เทศมณฑลปลายทาง",
                    "subtitle": "เปรียบเทียบสัดส่วนงานรายได้ต่ำ–กลาง–สูงในแต่ละเขตเศรษฐกิจของรัฐไอดาโฮ",
                    "type": "groupedBar",
                    "categories": [f"FIPS {k}" for k in top6],
                    "series": [
                        {"name": "SE01 (<=$1250)", "data": [cs[k][0] for k in top6]},
                        {"name": "SE02 ($1251-3333)", "data": [cs[k][1] for k in top6]},
                        {"name": "SE03 (>$3333)", "data": [cs[k][2] for k in top6]},
                    ],
                    "what": "Ada County (16001) มีงานรายได้สูง SE03 นำโด่ง ส่วนเขตเกษตร/บริการรอบนอกมีสัดส่วน SE01–SE02 ใกล้เคียงกัน",
                    "so_what": "โครงสร้างค่าจ้างของแรงงานกระจายตัวต่างกันชัดเจนระหว่างเมืองหลวงและเขตภูมิภาค",
                    "now_what": "ใช้สัดส่วน SE01–SE03 วางแผนค่าครองชีพและที่อยู่อาศัยรองรับแรงงานรายเขต",
                },
            }

        return step, finish

    # P13: Season x Station Tier (Urban vs Suburban) Avg PM2.5 | Class balance: station
    if fname == "P13.csv":
        cls = Counter()
        suburban = {"Dingling", "Huairou", "Changping", "Shunyi"}
        psum = defaultdict(lambda: defaultdict(float))
        pcnt = defaultdict(lambda: defaultdict(int))

        def step(r):
            st = r[16]
            cls[st] += 1
            pm = _sf(r[4])
            if pm is not None:
                m = int(r[1])
                sea = "Winter (ธ.ค.–ก.พ.)" if m in (12, 1, 2) else ("Spring (มี.ค.–พ.ค.)" if m in (3, 4, 5) else ("Summer (มิ.ย.–ส.ค.)" if m in (6, 7, 8) else "Autumn (ก.ย.–พ.ย.)"))
                tier = "Suburban (ชานเมือง)" if st in suburban else "Urban (เขตเมือง)"
                psum[sea][tier] += pm
                pcnt[sea][tier] += 1

        def finish(rows: int):
            seasons = ["Spring (มี.ค.–พ.ค.)", "Summer (มิ.ย.–ส.ค.)", "Autumn (ก.ย.–พ.ย.)", "Winter (ธ.ค.–ก.พ.)"]
            tiers = ["Urban (เขตเมือง)", "Suburban (ชานเมือง)"]
            return {
                "class_balance": _fmt_balance("station", cls, rows),
                "stratified": {
                    "id": "p13_stratified",
                    "title": "การแบ่งชั้น (Stratified): PM2.5 เฉลี่ย (µg/m³) ตามฤดูกาล × กลุ่มสถานี",
                    "subtitle": "Urban (8 สถานีในเมือง) vs Suburban (4 สถานีชานเมืองตอนเหนือ)",
                    "type": "groupedBar",
                    "categories": seasons,
                    "series": [{"name": tr, "data": [round(psum[s][tr] / max(1, pcnt[s][tr]), 1) for s in seasons]} for tr in tiers],
                    "what": "PM2.5 พุ่งสูงใน Winter ทั้งในเมือง (~101+ µg/m³) และชานเมือง และลดลงต่ำสุดใน Summer",
                    "so_what": "ช่องว่างระหว่างเขตเมืองกับชานเมืองขยายกว้างขึ้นในช่วงฤดูหนาวและฤดูใบไม้ร่วง",
                    "now_what": "เน้นมาตรการลดการเผาไหม้และจำกัดจราจรในเขตเมืองเป็นพิเศษช่วง พ.ย.–ก.พ.",
                },
            }

        return step, finish

    # P14: Top 5 Event Types x Year (2020-2024) | Class balance: EVENT_TYPE
    if fname == "P14.csv":
        cls = Counter()
        ey = defaultdict(Counter)

        def step(r):
            ev = r[6]
            y = r[4]
            cls[ev] += 1
            ey[ev][y] += 1

        def finish(rows: int):
            top5 = [k for k, _ in cls.most_common(5)]
            yrs = sorted({y for e in top5 for y in ey[e].keys()})
            return {
                "class_balance": _fmt_balance("EVENT_TYPE", cls, rows),
                "stratified": {
                    "id": "p14_stratified",
                    "title": "การแบ่งชั้น (Stratified): จำนวนเหตุภัยพิบัติรายปี × Top 5 ประเภทเหตุการณ์",
                    "subtitle": "เปรียบเทียบแนวโน้ม 2020–2024 แยกตามชนิดภัย",
                    "type": "groupedBar",
                    "categories": yrs,
                    "series": [{"name": ev, "data": [ey[ev][y] for y in yrs]} for ev in top5],
                    "what": "Thunderstorm Wind และ Hail มีปริมาณสูงทุกปีและขยับขึ้นในปี 2023–2024 ขณะที่ Flash Flood ผันผวนตามปี",
                    "so_what": "แนวโน้มภัยพิบัติรวมไม่ได้เกิดจากเหตุการณ์ชนิดเดียว แต่เร่งตัวในกลุ่มพายุฝนฟ้าคะนองและลูกเห็บ",
                    "now_what": "จัดแผนประกันภัยและเตือนภัยแยกตามชนิดเหตุการณ์ความถี่สูงในแต่ละปี",
                },
            }

        return step, finish

    # P15: Season (Winter vs Summer) x Time of Day Mean kWh/30m | Class balance: household_id
    if fname == "P15.csv":
        cls = Counter()
        ksum = defaultdict(lambda: defaultdict(float))
        kcnt = defaultdict(lambda: defaultdict(int))

        def step(r):
            cls[r[0]] += 1
            val = _sf(r[3])
            ts = r[2]
            if val is not None and len(ts) >= 13:
                m = int(ts[5:7])
                h = int(ts[11:13])
                sea = "Winter (ธ.ค.–ก.พ.)" if m in (12, 1, 2) else ("Summer (มิ.ย.–ส.ค.)" if m in (6, 7, 8) else "Spring/Autumn")
                tod = "00-05 ดึก" if h < 6 else ("06-11 เช้า" if h < 12 else ("12-17 บ่าย" if h < 18 else "18-23 ค่ำ"))
                ksum[tod][sea] += val
                kcnt[tod][sea] += 1

        def finish(rows: int):
            tods = ["00-05 ดึก", "06-11 เช้า", "12-17 บ่าย", "18-23 ค่ำ"]
            seas = ["Winter (ธ.ค.–ก.พ.)", "Spring/Autumn", "Summer (มิ.ย.–ส.ค.)"]
            return {
                "class_balance": _fmt_balance("household_id", cls, rows),
                "stratified": {
                    "id": "p15_stratified",
                    "title": "การแบ่งชั้น (Stratified): ค่าเฉลี่ย kWh/30 นาที ตามช่วงเวลาของวัน × ฤดูกาล",
                    "subtitle": "เปรียบเทียบโปรไฟล์การใช้ไฟ 29 ครัวเรือนระหว่าง Winter vs Summer",
                    "type": "groupedBar",
                    "categories": tods,
                    "series": [{"name": s, "data": [round(ksum[t][s] / max(1, kcnt[t][s]), 4) for t in tods]} for s in seas],
                    "what": "ช่วง 18:00–23:00 น. ใน Winter มียอดใช้ไฟสูงสุดของปี ขณะที่ช่วงกลางคืน 00:00–05:00 น. ต่ำที่สุดในทุกฤดู",
                    "so_what": "พฤติกรรมโหลดไฟฟ้ารายวันเปลี่ยนระดับตามฤดูกาลอย่างมีระบบ (Peak เย็น-ค่ำในฤดูหนาว)",
                    "now_what": "ใช้โมเดลพยากรณ์โหลดไฟที่รวมตัวแปรปฏิสัมพันธ์ระหว่างชั่วโมงและฤดูกาล",
                },
            }

        return step, finish

    # P16: Wilderness Area (1-4) x Top 4 Cover Types Plot Count | Class balance: cover_type
    if fname == "P16.csv":
        cls = Counter()
        wc = defaultdict(Counter)
        cov_names = {"1": "Spruce/Fir (1)", "2": "Lodgepole Pine (2)", "3": "Ponderosa Pine (3)", "7": "Krummholz (7)"}

        def step(r):
            ct = r[54]
            cls[f"Cover {ct}"] += 1
            for i in range(4):
                if r[10 + i] == "1":
                    wc[f"Area {i+1}"][ct] += 1
                    break

        def finish(rows: int):
            areas = ["Area 1", "Area 2", "Area 3", "Area 4"]
            cts = ["1", "2", "3", "7"]
            return {
                "class_balance": _fmt_balance("cover_type", cls, rows),
                "stratified": {
                    "id": "p16_stratified",
                    "title": "การแบ่งชั้น (Stratified): จำนวนแปลงป่าตามเขต Wilderness Area × ชนิดป่าหลัก",
                    "subtitle": "เปรียบเทียบองค์ประกอบชนิดป่าในเขตพื้นที่อนุรักษ์ทั้ง 4 แห่ง",
                    "type": "groupedBar",
                    "categories": areas,
                    "series": [{"name": cov_names[c], "data": [wc[a][c] for a in areas]} for c in cts],
                    "what": "Area 1/2/3 เด่นด้วย Spruce/Fir และ Lodgepole Pine ขณะที่ Area 4 (พื้นที่ต่ำและแห้งกว่า) เด่นด้วย Ponderosa Pine",
                    "so_what": "เขตพื้นที่ป่าแต่ละแห่งมีระบบนิเวศต่างกันชัดเจน แม้ไม่ดูความสูงก็ช่วยจำแนกชนิดป่าได้",
                    "now_what": "คงตัวแปร wilderness_area ร่วมกับ elevation ในโมเดลจำแนกชนิดป่า",
                },
            }

        return step, finish

    # P17: Borough x Tree Status (Alive vs Dead/Stump) | Class balance: status
    if fname == "P17.csv":
        cls = Counter()
        bs = defaultdict(Counter)
        b_tot = Counter()

        def step(r):
            st = r[5] or "(ว่าง)"
            b = r[14] or "(ไม่ระบุ)"
            cls[st] += 1
            b_tot[b] += 1
            bs[b][st] += 1

        def finish(rows: int):
            boros = [k for k, _ in b_tot.most_common(5)]
            return {
                "class_balance": _fmt_balance("status", cls, rows),
                "stratified": {
                    "id": "p17_stratified",
                    "title": "การแบ่งชั้น (Stratified): สัดส่วนต้นไม้ตาย/ตอไม้ (Dead+Stump %) × เขต",
                    "subtitle": "เปรียบเทียบอัตราต้นไม้ที่ต้องรื้อถอน/ปลูกทดแทนใน 5 เขตของ NYC",
                    "type": "bar",
                    "categories": boros,
                    "series": [{"name": "Dead + Stump (%)", "data": [round((bs[b]["Dead"] + bs[b]["Stump"]) / max(1, b_tot[b]) * 100.0, 2) for b in boros]}],
                    "what": "อัตราต้นไม้ตายและตอไม้อยู่ราว 4%–6% โดยแต่ละเขตมีสัดส่วนต่างกันตามความหนาแน่นเมือง",
                    "so_what": "กลุ่ม Dead และ Stump เป็นสาเหตุที่คอลัมน์ health/spc_common ว่างพร้อมกัน ~4.62%",
                    "now_what": "จัดลำดับความสำคัญการรื้อถอนตอไม้ในเขตที่มีสัดส่วน Dead+Stump สูงสุดก่อน",
                },
            }

        return step, finish

    # P18: Activity Group x Term Phase Total Clicks | Class balance: activity_type
    if fname == "P18.csv":
        cls = Counter()
        ap = defaultdict(int)
        ap_grid = defaultdict(Counter)

        def step(r):
            act = r[6]
            cl = int(r[5]) if r[5] else 0
            d = int(r[4]) if r[4] else 0
            cls[act] += 1
            ap[act] += cl
            phase = "ก่อนเปิดเรียน (<0)" if d < 0 else ("ครึ่งแรก (0–90 วัน)" if d <= 90 else "ครึ่งหลัง (>90 วัน)")
            ap_grid[act][phase] += cl

        def finish(rows: int):
            top5 = sorted(ap.keys(), key=lambda k: ap[k], reverse=True)[:5]
            phases = ["ก่อนเปิดเรียน (<0)", "ครึ่งแรก (0–90 วัน)", "ครึ่งหลัง (>90 วัน)"]
            return {
                "class_balance": _fmt_balance("activity_type", cls, rows),
                "stratified": {
                    "id": "p18_stratified",
                    "title": "การแบ่งชั้น (Stratified): ยอดคลิกรวมตาม Top 5 สื่อ × ช่วงเวลาของเทอม",
                    "subtitle": "ก่อนเปิดเรียน (<0) vs ครึ่งแรก (0–90 วัน) vs ครึ่งหลัง (>90 วัน)",
                    "type": "groupedBar",
                    "categories": top5,
                    "series": [{"name": ph, "data": [ap_grid[a][ph] for a in top5]} for ph in phases],
                    "what": "oucontent และ forumng มีการใช้งานสูงสุดในครึ่งแรกของเทอมแล้วลดลงในครึ่งหลัง",
                    "so_what": "การมีส่วนร่วมของผู้เรียนลดลงตามเวลาหลังผ่านช่วงกลางภาค",
                    "now_what": "ออกแบบกิจกรรมกระตุ้นการมีส่วนร่วมบน forumng และ quiz ช่วงครึ่งหลังของเทอม",
                },
            }

        return step, finish

    # P19: Hour Slot (00:00 vs 12:00 UTC) x Project (en vs en.m) Mean Pageviews per Page | Class balance: project
    if fname == "P19.csv":
        cls = Counter()
        vsum = defaultdict(lambda: defaultdict(int))
        vcnt = defaultdict(lambda: defaultdict(int))

        def step(r):
            slot = r[0]
            proj = r[1]
            v = int(r[3]) if r[3] else 0
            cls[proj] += 1
            vsum[slot][proj] += v
            vcnt[slot][proj] += 1

        def finish(rows: int):
            slots = sorted(vsum.keys())
            projs = ["en", "en.m"]
            return {
                "class_balance": _fmt_balance("project", cls, rows),
                "stratified": {
                    "id": "p19_stratified",
                    "title": "การแบ่งชั้น (Stratified): ยอดวิวเฉลี่ยต่อหน้า ตามเวลา UTC × อุปกรณ์ (en vs en.m)",
                    "subtitle": "เปรียบเทียบ Pageviews เฉลี่ยต่อบทความในแต่ละช่วงเวลา",
                    "type": "groupedBar",
                    "categories": slots,
                    "series": [{"name": p, "data": [round(vsum[s][p] / max(1, vcnt[s][p]), 2) for s in slots]} for p in projs],
                    "what": "ทั้งยอดรวมและค่าเฉลี่ยต่อหน้าของ en.m (Mobile) สูงกว่า en (Desktop) ในช่วง 00:00 และ 12:00 UTC",
                    "so_what": "ปริมาณการอ่านบนมือถือไม่ได้เกิดจากจำนวนหน้าที่มากกว่าเพียงอย่างเดียว แต่มีอัตราการเปิดอ่านต่อหน้าสูงกว่าด้วย",
                    "now_what": "ปรับการจัดวางเนื้อหาบทความวิกิพีเดียและโครงสร้างแคชให้เหมาะกับหน้าจอมือถือเป็นอันดับแรก",
                },
            }

        return step, finish

    # P20: Age Group x Sex High-Income (>$50K) Rate (%) | Class balance: income_bracket
    cls = Counter()
    tot = defaultdict(Counter)
    hi = defaultdict(Counter)

    def step(r):
        inc = r[41]
        cls[inc] += 1
        age = int(r[0]) if r[0] else 0
        sex = r[12] or "Unknown"
        grp = "< 25 ปี" if age < 25 else ("25–44 ปี" if age < 45 else ("45–64 ปี" if age < 65 else "65+ ปี"))
        tot[grp][sex] += 1
        if "50000+" in inc:
            hi[grp][sex] += 1

    def finish(rows: int):
        grps = ["< 25 ปี", "25–44 ปี", "45–64 ปี", "65+ ปี"]
        sexes = ["Male", "Female"]
        return {
            "class_balance": _fmt_balance("income_bracket", cls, rows),
            "stratified": {
                "id": "p20_stratified",
                "title": "การแบ่งชั้น (Stratified): อัตราผู้มีรายได้ >$50,000 (%) ตามช่วงอายุ × เพศ",
                "subtitle": "วิเคราะห์ปฏิสัมพันธ์ระหว่างช่วงวัยและเพศต่อโอกาสมีรายได้สูง",
                "type": "groupedBar",
                "categories": grps,
                "series": [{"name": sx, "data": [round(hi[g][sx] / max(1, tot[g][sx]) * 100.0, 2) for g in grps]} for sx in sexes],
                "what": "สัดส่วนผู้มีรายได้ >$50K พุ่งสูงสุดในช่วงอายุ 45–64 ปี ทั้งในเพศชายและหญิง โดยเพศชายมีอัตราสูงกว่าในทุกช่วงอายุ (ข้อมูลปี 1994–1995)",
                "so_what": "ปัจจัยอายุและเพศมีผลร่วมกันอย่างชัดเจน (ช่วงวัย 45–64 เป็นจุดพีคของรายได้)",
                "now_what": "ใส่ฟีเจอร์ปฏิสัมพันธ์ (Age × Sex × Education) และจัดการ Class Imbalance ก่อนฝึกโมเดลทำนายรายได้",
            },
        }

    return step, finish


def _fmt_balance(col_name: str, counter: Counter, total: int) -> dict:
    top = counter.most_common(6)
    items = [
        {"category": k, "count": v, "pct": round(v / max(1, total) * 100.0, 2)}
        for k, v in top
    ]
    maj_pct = items[0]["pct"] if items else 0.0
    min_pct = items[-1]["pct"] if items else 0.0
    imbalanced = len(counter) >= 2 and (maj_pct >= 70.0 or (min_pct > 0 and maj_pct / min_pct >= 5.0))
    return {
        "column": col_name,
        "unique_count": len(counter),
        "denominator": total,
        "is_imbalanced": imbalanced,
        "summary_note": (
            f"พบความไม่สมดุลของหมวดหมู่ใน {col_name} (สูงสุด {maj_pct}% vs ต่ำสุดใน Top {min_pct}%) — ควรใช้ Stratified Sampling / ดูอัตราส่วนเทียบฐาน"
            if imbalanced
            else f"การกระจายหมวดหมู่ใน {col_name} ค่อนข้างสมดุล ({len(counter)} กลุ่ม)"
        ),
        "top_categories": items,
    }
