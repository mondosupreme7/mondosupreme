import os
import docx
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.enum.section import WD_ORIENT, WD_SECTION
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import qn, nsdecls

# Color Palette
NAVY = RGBColor(0x1B, 0x36, 0x5D)
SLATE = RGBColor(0x2C, 0x52, 0x82)
STEEL = RGBColor(0x4A, 0x55, 0x68)
DARK_TEXT = RGBColor(0x1A, 0x20, 0x2C)
CRIMSON = RGBColor(0x9B, 0x1C, 0x1C)
AMBER_TEXT = RGBColor(0x92, 0x40, 0x0E)
GREEN_TEXT = RGBColor(0x16, 0x65, 0x34)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)

HEX_NAVY = "1B365D"
HEX_SLATE = "2C5282"
HEX_ICE = "F0F4F8"
HEX_ALT = "F8FAFC"
HEX_BORDER = "CBD5E0"
HEX_RED_BG = "FDE8E8"
HEX_AMBER_BG = "FEF3C7"
HEX_GREEN_BG = "ECFDF5"
HEX_CALLOUT_BG = "EDF2F7"

FONT_NAME = "Calibri"


def set_cell_shading(cell, fill_hex):
    tcPr = cell._tc.get_or_add_tcPr()
    for child in list(tcPr):
        if child.tag == qn("w:shd"):
            tcPr.remove(child)
    shd = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>')
    tcPr.append(shd)


def set_cell_margins(cell, top=35, bottom=35, left=65, right=65):
    tcPr = cell._tc.get_or_add_tcPr()
    for child in list(tcPr):
        if child.tag == qn("w:tcMar"):
            tcPr.remove(child)
    tcMar = parse_xml(
        f'<w:tcMar {nsdecls("w")}>'
        f'<w:top w:w="{top}" w:type="dxa"/>'
        f'<w:bottom w:w="{bottom}" w:type="dxa"/>'
        f'<w:left w:w="{left}" w:type="dxa"/>'
        f'<w:right w:w="{right}" w:type="dxa"/>'
        f'</w:tcMar>'
    )
    tcPr.append(tcMar)


def set_table_borders(table, border_color=HEX_BORDER):
    tblPr = table._tbl.tblPr
    for child in list(tblPr):
        if child.tag == qn("w:tblBorders"):
            tblPr.remove(child)
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'<w:top w:val="single" w:sz="6" w:space="0" w:color="{HEX_NAVY}"/>'
        f'<w:bottom w:val="single" w:sz="6" w:space="0" w:color="{HEX_NAVY}"/>'
        f'<w:insideH w:val="single" w:sz="4" w:space="0" w:color="{border_color}"/>'
        f'<w:left w:val="none"/>'
        f'<w:right w:val="none"/>'
        f'<w:insideV w:val="none"/>'
        f'</w:tblBorders>'
    )
    tblPr.append(borders)


def set_row_cant_split(row):
    trPr = row._tr.get_or_add_trPr()
    trPr.append(parse_xml(f'<w:cantSplit {nsdecls("w")}/>'))


def set_row_header(row):
    trPr = row._tr.get_or_add_trPr()
    trPr.append(parse_xml(f'<w:tblHeader {nsdecls("w")}/>'))


def set_table_col_widths(table, widths_inches):
    table.autofit = False
    tblGrid = table._tbl.tblGrid
    if tblGrid is not None:
        table._tbl.remove(tblGrid)
    grid = OxmlElement("w:tblGrid")
    for w in widths_inches:
        col = OxmlElement("w:gridCol")
        col.set(qn("w:w"), str(int(w * 1440)))
        grid.append(col)
    table._tbl.insert(1, grid)
    for row in table.rows:
        for idx, w in enumerate(widths_inches):
            cell = row.cells[idx]
            cell.width = Inches(w)
            tcPr = cell._tc.get_or_add_tcPr()
            for child in list(tcPr):
                if child.tag == qn("w:tcW"):
                    tcPr.remove(child)
            tcW = OxmlElement("w:tcW")
            tcW.set(qn("w:w"), str(int(w * 1440)))
            tcW.set(qn("w:type"), "dxa")
            tcPr.append(tcW)


def add_page_number_field(run):
    fldChar1 = parse_xml(r'<w:fldChar %s w:fldCharType="begin"/>' % nsdecls('w'))
    instrText = parse_xml(r'<w:instrText %s xml:space="preserve"> PAGE </w:instrText>' % nsdecls('w'))
    fldChar2 = parse_xml(r'<w:fldChar %s w:fldCharType="separate"/>' % nsdecls('w'))
    fldChar3 = parse_xml(r'<w:fldChar %s w:fldCharType="end"/>' % nsdecls('w'))
    run._r.append(fldChar1)
    run._r.append(instrText)
    run._r.append(fldChar2)
    run._r.append(fldChar3)


def add_numpages_field(run):
    fldChar1 = parse_xml(r'<w:fldChar %s w:fldCharType="begin"/>' % nsdecls('w'))
    instrText = parse_xml(r'<w:instrText %s xml:space="preserve"> NUMPAGES </w:instrText>' % nsdecls('w'))
    fldChar2 = parse_xml(r'<w:fldChar %s w:fldCharType="separate"/>' % nsdecls('w'))
    fldChar3 = parse_xml(r'<w:fldChar %s w:fldCharType="end"/>' % nsdecls('w'))
    run._r.append(fldChar1)
    run._r.append(instrText)
    run._r.append(fldChar2)
    run._r.append(fldChar3)


def configure_header_footer(section, suppress_first=False):
    section.different_first_page_header_footer = suppress_first
    header = section.header
    header.is_linked_to_previous = False
    hp = header.paragraphs[0]
    hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    hp.paragraph_format.space_before = Pt(0)
    hp.paragraph_format.space_after = Pt(2)
    hrun = hp.add_run("EQUITY SCREEN SUMMARY — DEC 24, 2026  |  the owner")
    hrun.font.name = FONT_NAME
    hrun.font.size = Pt(7.5)
    hrun.font.color.rgb = STEEL

    footer = section.footer
    footer.is_linked_to_previous = False
    fp = footer.paragraphs[0]
    fp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    fp.paragraph_format.space_before = Pt(2)
    fp.paragraph_format.space_after = Pt(0)
    r1 = fp.add_run("Analysis Only — Half-Day Session (1:00 PM ET Close)   |   Page ")
    r1.font.name = FONT_NAME
    r1.font.size = Pt(7.5)
    r1.font.color.rgb = STEEL
    r_pg = fp.add_run()
    r_pg.font.name = FONT_NAME
    r_pg.font.size = Pt(7.5)
    r_pg.font.color.rgb = STEEL
    add_page_number_field(r_pg)
    r2 = fp.add_run(" of ")
    r2.font.name = FONT_NAME
    r2.font.size = Pt(7.5)
    r2.font.color.rgb = STEEL
    r_num = fp.add_run()
    r_num.font.name = FONT_NAME
    r_num.font.size = Pt(7.5)
    r_num.font.color.rgb = STEEL
    add_numpages_field(r_num)


def add_section_heading(doc, text, space_before=10, space_after=3):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(space_before)
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.keep_with_next = True
    pPr = p._p.get_or_add_pPr()
    pBdr = parse_xml(
        f'<w:pBdr {nsdecls("w")}>'
        f'<w:bottom w:val="single" w:sz="8" w:space="2" w:color="{HEX_NAVY}"/>'
        f'</w:pBdr>'
    )
    pPr.append(pBdr)
    run = p.add_run(text)
    run.font.name = FONT_NAME
    run.font.size = Pt(11.5)
    run.font.bold = True
    run.font.color.rgb = NAVY
    return p


def add_sub_heading(doc, text, space_before=5, space_after=2):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(space_before)
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.keep_with_next = True
    run = p.add_run(text)
    run.font.name = FONT_NAME
    run.font.size = Pt(9.2)
    run.font.bold = True
    run.font.color.rgb = SLATE
    return p


def add_body(doc, text, bold_prefix=None, size=8.5, space_after=2.5, color=DARK_TEXT, italic=False):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.line_spacing = 1.12
    if bold_prefix:
        rb = p.add_run(bold_prefix)
        rb.font.name = FONT_NAME
        rb.font.size = Pt(size)
        rb.font.bold = True
        rb.font.color.rgb = NAVY
    r = p.add_run(text)
    r.font.name = FONT_NAME
    r.font.size = Pt(size)
    r.font.italic = italic
    r.font.color.rgb = color
    return p


def add_bullet(doc, bold_prefix, text, size=8.2, space_after=1.5, flag_color=None):
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Inches(0.16)
    p.paragraph_format.first_line_indent = Inches(-0.10)
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.line_spacing = 1.10
    rb_dot = p.add_run("• ")
    rb_dot.font.name = FONT_NAME
    rb_dot.font.size = Pt(size)
    rb_dot.font.color.rgb = SLATE
    if bold_prefix:
        rb = p.add_run(bold_prefix)
        rb.font.name = FONT_NAME
        rb.font.size = Pt(size)
        rb.font.bold = True
        rb.font.color.rgb = flag_color if flag_color else DARK_TEXT
    r = p.add_run(text)
    r.font.name = FONT_NAME
    r.font.size = Pt(size)
    r.font.color.rgb = DARK_TEXT
    return p


def add_styled_table(doc, headers, rows, col_widths, font_size=7.6, alignments=None, row_highlights=None, pad_v=22, pad_h=45):
    """
    row_highlights: dict mapping row_index (0-based in rows) -> (fill_hex, text_color_or_None)
    """
    table = doc.add_table(rows=1 + len(rows), cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(table)

    # Header row
    hdr_row = table.rows[0]
    set_row_header(hdr_row)
    set_row_cant_split(hdr_row)
    for i, h in enumerate(headers):
        cell = hdr_row.cells[i]
        set_cell_shading(cell, HEX_NAVY)
        set_cell_margins(cell, top=pad_v + 8, bottom=pad_v + 8, left=pad_h, right=pad_h)
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        p = cell.paragraphs[0]
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing = 1.05
        if alignments and i < len(alignments):
            p.alignment = alignments[i]
        run = p.add_run(h)
        run.font.name = FONT_NAME
        run.font.size = Pt(font_size)
        run.font.bold = True
        run.font.color.rgb = WHITE

    # Data rows
    for r_idx, row_data in enumerate(rows):
        row = table.rows[r_idx + 1]
        set_row_cant_split(row)
        bg = HEX_ALT if r_idx % 2 == 1 else "FFFFFF"
        txt_override = None
        if row_highlights and r_idx in row_highlights:
            bg, txt_override = row_highlights[r_idx]
        for c_idx, val in enumerate(row_data):
            cell = row.cells[c_idx]
            if bg != "FFFFFF":
                set_cell_shading(cell, bg)
            set_cell_margins(cell, top=pad_v, bottom=pad_v, left=pad_h, right=pad_h)
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            p = cell.paragraphs[0]
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.06
            if alignments and c_idx < len(alignments):
                p.alignment = alignments[c_idx]

            # Support tuple (text, bold, color) or plain string
            if isinstance(val, tuple):
                txt, is_bold, col = val
                run = p.add_run(str(txt))
                run.font.name = FONT_NAME
                run.font.size = Pt(font_size)
                run.font.bold = is_bold
                run.font.color.rgb = col if col else (txt_override if txt_override else DARK_TEXT)
            else:
                run = p.add_run(str(val))
                run.font.name = FONT_NAME
                run.font.size = Pt(font_size)
                if c_idx == 0:
                    run.font.bold = True
                run.font.color.rgb = txt_override if txt_override else DARK_TEXT

    set_table_col_widths(table, col_widths)
    return table


def add_callout_box(doc, title, lines, fill_hex=HEX_CALLOUT_BG, border_hex=HEX_SLATE, font_size=7.8):
    tbl = doc.add_table(rows=1, cols=1)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    cell = tbl.cell(0, 0)
    set_cell_shading(cell, fill_hex)
    set_cell_margins(cell, top=50, bottom=50, left=100, right=90)
    tblPr = tbl._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'<w:left w:val="single" w:sz="18" w:space="0" w:color="{border_hex}"/>'
        f'<w:top w:val="none"/><w:right w:val="none"/><w:bottom w:val="none"/>'
        f'<w:insideH w:val="none"/><w:insideV w:val="none"/>'
        f'</w:tblBorders>'
    )
    tblPr.append(borders)
    set_row_cant_split(tbl.rows[0])
    p0 = cell.paragraphs[0]
    p0.paragraph_format.space_before = Pt(0)
    p0.paragraph_format.space_after = Pt(2)
    rt = p0.add_run(title)
    rt.font.name = FONT_NAME
    rt.font.size = Pt(font_size + 0.5)
    rt.font.bold = True
    rt.font.color.rgb = NAVY
    for idx, (prefix, body) in enumerate(lines):
        p = cell.add_paragraph()
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(1.2 if idx < len(lines) - 1 else 0)
        p.paragraph_format.line_spacing = 1.08
        if prefix:
            rp = p.add_run(prefix)
            rp.font.name = FONT_NAME
            rp.font.size = Pt(font_size)
            rp.font.bold = True
            rp.font.color.rgb = DARK_TEXT
        rb = p.add_run(body)
        rb.font.name = FONT_NAME
        rb.font.size = Pt(font_size)
        rb.font.color.rgb = DARK_TEXT
    set_table_col_widths(tbl, [7.5])
    return tbl


def build_document():
    doc = Document()

    # Configure default style
    normal = doc.styles["Normal"]
    normal.font.name = FONT_NAME
    normal.font.size = Pt(8.5)
    normal.font.color.rgb = DARK_TEXT

    # Page 1 & Portrait sections: 8.5 x 11, 0.5" margins -> 7.5" usable width
    sec0 = doc.sections[0]
    sec0.orientation = WD_ORIENT.PORTRAIT
    sec0.page_width = Inches(8.5)
    sec0.page_height = Inches(11.0)
    sec0.top_margin = Inches(0.45)
    sec0.bottom_margin = Inches(0.45)
    sec0.left_margin = Inches(0.50)
    sec0.right_margin = Inches(0.50)
    configure_header_footer(sec0, suppress_first=True)

    # =========================================================================
    # PAGE 1: ONE-PAGE EXECUTIVE OVERVIEW
    # =========================================================================
    banner = doc.add_table(rows=1, cols=1)
    banner.alignment = WD_TABLE_ALIGNMENT.CENTER
    bcell = banner.cell(0, 0)
    set_cell_shading(bcell, HEX_NAVY)
    set_cell_margins(bcell, top=80, bottom=80, left=130, right=130)
    bp1 = bcell.paragraphs[0]
    bp1.paragraph_format.space_before = Pt(0)
    bp1.paragraph_format.space_after = Pt(2)
    r_title = bp1.add_run("EQUITY SCREEN SUMMARY — THURSDAY, DECEMBER 24, 2026")
    r_title.font.name = FONT_NAME
    r_title.font.size = Pt(13.5)
    r_title.font.bold = True
    r_title.font.color.rgb = WHITE
    bp2 = bcell.add_paragraph()
    bp2.paragraph_format.space_before = Pt(0)
    bp2.paragraph_format.space_after = Pt(0)
    r_sub = bp2.add_run(
        "Prepared for the owner  |  Institutional Momentum Swing Framework (2-Wk to 3-Mo Holds; >$2B Cap, >1M ADV)  |  Analysis Only"
    )
    r_sub.font.name = FONT_NAME
    r_sub.font.size = Pt(8.0)
    r_sub.font.color.rgb = RGBColor(0xCB, 0xD5, 0xE0)
    set_table_col_widths(banner, [7.5])

    p_asof = doc.add_paragraph()
    p_asof.paragraph_format.space_before = Pt(4)
    p_asof.paragraph_format.space_after = Pt(4)
    r_ao1 = p_asof.add_run("Session & As-Of Timing: ")
    r_ao1.font.name = FONT_NAME
    r_ao1.font.size = Pt(7.9)
    r_ao1.font.bold = True
    r_ao1.font.color.rgb = NAVY
    r_ao2 = p_asof.add_run(
        "Dec 24, 2026 was a half-day US session closing at 1:00 PM ET. Nine screens use Dec 24 intraday prices pulled between 12:34 and 12:55 PM ET "
        "(volume averages exclude Dec 24 partial volume). Tight-Base was refreshed after 1:01 PM ET using Dec 24 closing prices. SPY benchmark: ~739.05–740.21 (1M +2.85–3.27%, 3M −3.76% to −4.16%)."
    )
    r_ao2.font.name = FONT_NAME
    r_ao2.font.size = Pt(7.9)
    r_ao2.font.color.rgb = STEEL

    # Table 1: All 10 Screens Summary
    add_sub_heading(doc, "1. Screen Inventory & Pass Counts (10 Screens)", space_before=2, space_after=2)
    screen_headers = ["Screen", "One-Line Criteria", "Pass", "As-Of (ET)"]
    screen_rows = [
        ["Oversold S&P 500", "S&P 500, TTM GAAP NI > 0, Wilder RSI(14) < 30, ±3% of SMA200, ADV > 1M, no near-term earnings/guide cut", ("0", True, CRIMSON), "~12:37 PM"],
        ["C-Suite Insider Buying", "≥2 CEO/CFO/COO open-market buys (30d), combined >$250K, ≥15% off 52wH, >$2B cap, >1M ADV", ("3*", True, AMBER_TEXT), "~12:35–12:45"],
        ["Sector Leaders (52wH)", "Top-3 30d sectors (XLC, XLK, XLI), ≥$5B cap, 50d ADV >1M, beat ETF 30d & 3m, rising 20/50 SMA, ≤8% off 52wH", ("5 (+1 alt)", True, NAVY), "~12:37 PM"],
        ["Value-Quality (FCF)", "US $5B–$100B cap, Fwd P/E <18, FCF yield >5%, ROIC >15%, 3Q YoY rev >0, ADV >1M; top 5 by FCF yield", ("5 (of 51)", True, NAVY), "~12:34–12:39"],
        ["Momentum Breakout", "US stocks >$2B cap, ADV20 >1M, ≤5% off 52wH, beat SPY 1M & 3M, Dec 23 rel vol ≥1.5x", ("1 (arb)", True, AMBER_TEXT), "~12:41–12:44"],
        ["Beat-and-Raise Gap", "Last 14d reporters >$2B cap, ADV >1M, beat EPS & rev, raised FY guide, gap up ≥2x vol, >ED low", ("4 (+1)", True, NAVY), "~12:45 PM"],
        ["Stage 2 Pullback", "Growth/Ind >$2B cap, ADV >1M, Stage 2 SMAs, 5–12% off 2-wk high on declining vol, no downgrades", ("5*", True, AMBER_TEXT), "~12:43–12:45"],
        ["GARP + Moat", "Leading 90d sectors (ex-XLK), ≥$2B cap, ADV20 >1M, PEG <1.5, D/E <0.5, FY26E & FY27E EPS >15%", ("9 carded", True, NAVY), "~12:50 PM"],
        ["Dividend Growth + FCF", "10+ yr div growth, EPS payout <60%, yield 3–6%, >$2B cap, ADV20 >1M; FCF vs dividends flagged", ("32 (7 fail)", True, CRIMSON), "~12:55 PM"],
        ["Tight-Base Breakout", "$2B–$50B cap, ADV >1M, 3M gain ≥20%, 10–25d base <10% wide, ≤3% off base high, ex-deal-pinned", ("8", True, NAVY), "1:00 PM close"],
    ]
    add_styled_table(
        doc, screen_headers, screen_rows,
        col_widths=[1.45, 4.55, 0.72, 0.78],
        font_size=7.3,
        alignments=[WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.RIGHT],
        pad_v=20, pad_h=45
    )
    p_fn = doc.add_paragraph()
    p_fn.paragraph_format.space_before = Pt(1.5)
    p_fn.paragraph_format.space_after = Pt(3)
    r_fn = p_fn.add_run("*Liquidity/caveat flags on passing names: DEI (common-only cap ~$1.68B < $2B floor), DUOL (20d ADV 0.98M < 1M; 50d 1.26M), PB/UBSI/SSB (50d ADV < 1M), GEO (quant downgrades), SGRY (merger-arb).")
    r_fn.font.name = FONT_NAME
    r_fn.font.size = Pt(6.9)
    r_fn.font.italic = True
    r_fn.font.color.rgb = CRIMSON

    # Table 2: 7 Standout Setups
    add_sub_heading(doc, "2. Standout Swing Setups Across All Screens (7 Names — All Clear >$2B Cap & >1M ADV)", space_before=2, space_after=2)
    so_headers = ["Ticker", "Screen", "Price", "Key Levels (Entry / Stop / Target)", "Why It Stands Out"]
    so_rows = [
        ["CSCO", "Sector Ldrs #1\n(Mom. near miss)", "$132.77", "130.50–132.80 / <128.90 / 139.00", "Mega-cap ($523B, 25M ADV) XLK leader (+34.3 pp 30d vs ETF), tight 4d flag −0.9% off 52wH; FY27 AI rev raised to ~$9B ($9.3B orders)."],
        ["PANW", "Sector Ldrs #2", "$499.39", "490–500 / <478.50 / 534.50", "Liquid ($410B, 7.8M ADV) cyber leader (+47.7 pp 3m vs XLK), 4d flag −1.5% off high; NGS ARR +66%, FY27 materially raised."],
        ["TKO", "Sector Ldrs #3", "$227.27", "222–226 / <219.90 / 240–245", "Leader in #1 30d sector (XLC +13.2%), −0.15% from ATH ($227.61); 2nd straight FY26 raise (UFC rev +60%, adj. EBITDA +54%)."],
        ["JBL", "Beat & Raise #1", "$300.80", "ED low 266.72 (no formal card)", "Strongest earnings catalyst: EPS +22.5%, rev +14.0%, FY27 rev raised $44.5B→$50.4B, +20.8% gap on 3.83x vol; next earn ~mid-Mar."],
        ["FROG", "Stage 2 #2", "$117.06", "114.00–115.50 / <111.50 / 124.12", "Cleanest liquid Stage 2 pullback ($14.6B, 3.0M ADV): −5.7% off 52wH on 0.55x vol into rising SMA20; Q3 cloud +60%, FY26 raised."],
        ["MGNI", "GARP + Moat #1", "$33.18", "31.80–32.50 / <29.70 / 37.50", "Bullish SMA stack (+42.6 pts 3M RS), −2.1% off 52wH after 5.8x Dec 18 breakout; 99% CTV coverage, PEG 1.06, FY26/27E EPS +35%/+17%."],
        ["YUMC", "Tight-Base #1", "$52.92", "53.85–54.40 / 51.20 / 57.37", "Flattest 21-session base (7.0% width, net +1.1%) after +30.8% 3M run; 2nd-half vol 0.51x; 15 straight Qs txn growth, R:R 1.33."],
    ]
    add_styled_table(
        doc, so_headers, so_rows,
        col_widths=[0.52, 0.98, 0.58, 1.52, 3.90],
        font_size=7.2,
        alignments=[WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.RIGHT, WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.LEFT],
        pad_v=20, pad_h=40
    )

    # Box 3: Cross-Screen Overlaps
    p_sp = doc.add_paragraph()
    p_sp.paragraph_format.space_before = Pt(3)
    p_sp.paragraph_format.space_after = Pt(0)
    add_callout_box(
        doc,
        "3. Cross-Screen Overlaps (Names Appearing in Multiple Screens)",
        [
            ("CSCO: ", "Passed Sector Leaders (#1, XLK) and was top near miss in Momentum Breakout (Dec 23 rel vol 1.41x vs 1.5x cutoff; 1.73x vs 50d avg)."),
            ("SGRY: ", "Sole passer in Momentum Breakout (merger-arb: HealthSpan $25 cash + ticking fee vs $28 proposal) and excluded in Tight-Base as deal-pinned (cited there as UnitedHealth bid)."),
            ("EIX & ACN: ", "Both passed Dividend Growth (#1 EIX 5.74% yield [FCF FAIL]; #29 ACN 3.04% yield [2.73x FCF]). EIX was a Tight-Base near miss (below SMA200); ACN was a Beat-and-Raise near miss (EPS guide cut on FX)."),
            ("Other Notable Overlaps: ", "ADM (Div Growth #25 [FCF FAIL]; Dec 23 Oversold RSI 29.81); KMB (Div Growth #4 [payout caveat]; Cutler-only RSI <30 in Oversold); LEN (Oversold near miss; Beat-and-Raise gap-down); BB (Momentum near miss 1.20x rv; Beat-and-Raise beat/raise but gapped down −2.5%); VRSK (Sector Leaders alt; Tight-Base near miss); CART (excluded as DoorDash merger-arb in both GARP and Tight-Base); META (excluded in Sector Leaders & GARP)."),
        ],
        font_size=7.3
    )

    # Force Page Break after Page 1
    doc.add_page_break()

    # =========================================================================
    # SECTION 2: OVERSOLD S&P 500 MEAN-REVERSION
    # =========================================================================
    add_section_heading(doc, "Screen 1: Oversold S&P 500 Mean-Reversion", space_before=0)
    add_body(doc, "S&P 500 member; TTM GAAP net income > 0; Wilder RSI(14) < 30; price within ±3% of 200-day SMA; ADV > 1M shares; no earnings through Jan 7, 2027; no downward guidance revision in ~90 days. As of ~12:37 PM ET (intraday).", bold_prefix="Criteria & As-Of: ")
    add_body(doc, "0 passes across 503 S&P 500 tickers (500 with ≥220 sessions). Both Finviz and independent Wilder RSI calculation found only two members under RSI 30 (LEN and CRM), neither within ±3% of SMA200. Among 92 members within ±3% of SMA200, lowest Wilder RSI was IFF (38.81).", bold_prefix="Result: ", color=CRIMSON)

    add_styled_table(
        doc,
        ["Ticker (Near Miss)", "Price", "Wilder RSI", "SMA200 (Dist)", "ADV20", "RS 1M / 3M", "TTM GAAP NI", "Next Earnings", "Why Excluded"],
        [
            ["LEN", "$63.35", "25.22*", "$84.87 (−25.35%)", "6.08M", "−28.39 / −18.79 pp", "$832M", "Mar 11, 2027 (proj.)", "Far below SMA200; FY27 delivery cut"],
            ["CRM", "$156.34", "26.39*", "$195.78 (−20.15%)", "10.35M", "−22.03 / −29.11 pp", "$9.61B", "Feb 24, 2027 (proj.)", "Far below SMA200; Q4 guide < cons."],
        ],
        col_widths=[0.95, 0.58, 0.62, 1.05, 0.55, 1.05, 0.68, 0.92, 1.10],
        font_size=7.4,
        alignments=[WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.RIGHT, WD_ALIGN_PARAGRAPH.RIGHT, WD_ALIGN_PARAGRAPH.RIGHT, WD_ALIGN_PARAGRAPH.RIGHT, WD_ALIGN_PARAGRAPH.RIGHT, WD_ALIGN_PARAGRAPH.RIGHT, WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.LEFT],
        row_highlights={0: (HEX_RED_BG, None), 1: (HEX_AMBER_BG, None)}
    )
    add_bullet(doc, "LEN Watch-Outs: ", "FY27 deliveries guided ~70,000 vs 77,670 in FY26 (Q4 19,448 vs 22,000–23,000 guide) — treated as downward revision. Dec 21 price target cuts; class-action lead-plaintiff deadline Jan 11, 2027. (*Summary notes 25.30 vs 25.22 detail.)")
    add_bullet(doc, "CRM Watch-Outs: ", "Raised FY27 revenue midpoint by $75M, but Q4 revenue ($12.14–12.29B vs $12.343B) and adj. EPS ($3.39–3.41 vs $3.54) guided below consensus (borderline). KeyBanc downgraded on AI concerns (Dec 16/21). (*Summary notes 26.18 vs 26.39 detail.)")
    add_body(doc, "Dec 23 closes had 6 names < RSI 30 (CRM 22.05, LEN 25.10, LYB 28.84, NVR 29.10, ADM 29.81, WSM 29.82), none within 5% of SMA200. Cutler RSI <30 within ±3% of SMA200 (IFF, AMCR, KMB, JNJ, PKG, BF.B, OTIS, HD, PNW, AOS, LOW, APD) had Wilder RSI 38.81–45.61 and are excluded. Short-history members (FDXF, HONA, VYLR) lacked a 200d SMA and were not oversold.", bold_prefix="Near Misses & Exclusions: ", size=8.0, color=STEEL)

    # =========================================================================
    # SECTION 3: C-SUITE INSIDER BUYING
    # =========================================================================
    add_section_heading(doc, "Screen 2: C-Suite Insider Buying", space_before=8)
    add_body(doc, "≥2 distinct C-suite officers (CEO/CFO/COO only; President-only/directors excluded) with Form 4 open-market purchases (code P, non-10b5-1) from Nov 24–Dec 24, 2026, combined >$250K, stock ≥15% below 52-week high, >$2B cap, >1M ADV. As of ~12:35–12:45 PM ET (EDGAR Form 4s through Dec 23 9:57 PM ET). Pass count: 3 (1 borderline on cap).", bold_prefix="Criteria & As-Of: ")

    add_styled_table(
        doc,
        ["Ticker", "Price", "C-Suite Open-Mkt Buys (Avg Cost)", "Off 52wH", "Mkt Cap / ADV20", "Entry / Stop / Target", "Next Earnings"],
        [
            ["GLXY", "$10.69", "CEO + CFO: $7,244,824 ($10.0623 / 720K sh)", "−70.4% ($36.10)", "$4.12B / 9.43M", "Not specified in screen", "Not posted"],
            [("DEI*", True, CRIMSON), "$10.03", "CEO + COO: $1,999,470 ($9.13 / 219K sh)", "−22.7% ($12.97)", ("$2.02–2.06B* / 2.84M", True, CRIMSON), "Not specified in screen", "Not posted"],
            ["MTDR", "$45.41", "CEO + COO: $1,075,076 ($44.7575 / 24K sh)", "−32.1% ($66.84)", "$5.62B / 1.89M", "Not specified in screen", "Not posted"],
        ],
        col_widths=[0.55, 0.56, 2.28, 0.92, 1.18, 1.25, 0.76],
        font_size=7.4,
        alignments=[WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.RIGHT, WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.RIGHT, WD_ALIGN_PARAGRAPH.RIGHT, WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.LEFT],
        row_highlights={1: (HEX_AMBER_BG, None)}
    )
    add_bullet(doc, "GLXY Watch-Outs: ", "Severe downtrend (1M RS −10.33 pp, 3M RS −51.77 pp; below SMA50 $13.06 & SMA200 $21.87; RSI14 46.8). Tied to BTC (~$49.7K, 3M −38.9%). Catalysts: Q3 profit $323M + $200M buyback (Oct 27), BitGo $100M ruling (Dec 21/22).")
    add_bullet(doc, "DEI Watch-Outs (*LIQUIDITY FLOOR FLAG): ", "Total market cap $2.02–$2.06B is borderline; common-only market cap is ~$1.68B (fails the owner's $2B floor on common-only basis). Cut dividend $0.19→$0.10 on Dec 3 (52w low Dec 4). Above SMA20/50 ($9.59/$9.77), below SMA200 ($10.76); 1M RS +3.26 pp, 3M RS +6.27 pp. Rate-sensitive (10y ~5.03%).", flag_color=CRIMSON)
    add_bullet(doc, "MTDR Watch-Outs: ", "Below all SMAs (SMA20 $46.12, SMA50 $50.70, SMA200 $54.46; RSI14 43.6; 1M RS −7.86 pp, 3M RS −7.78 pp). Dropped −7.1% Dec 11 on oil slide (WTI ~$81.16, 3M −12.2%). Note: CEO's Nov 23 buy (3,000 sh) excluded as outside window.")
    add_body(doc, "CLF ($2.73M CEO+CFO, $7.8B cap) failed drawdown (−11.2% vs 15%). Excluded on liquidity/size (<$2B cap): TROX ($304M), REI ($249M), BHR ($136M, 0.84M ADV), JUSH ($56M, OTCQX; $10M CEO row was private placement). BORR excluded (cashless option exercises, not open-market). LIS (IPO buy + President) & XZO (President) excluded. Two-buyer ≤$250K near misses: IE ($216K), UEC ($177K, $2.94B cap). Single-buyer ≥$250K liquid near misses (unverified): TEAM ($36.28M), MCHP ($1.98M), CGON ($1.71M), FIVN ($1.50M), SF ($1.00M), BULL ($0.78M), GLNG ($0.68M).", bold_prefix="Near Misses & Exclusions: ", size=8.0, color=STEEL)

    # =========================================================================
    # SECTION 4: SECTOR LEADERS NEAR 52-WEEK HIGHS
    # =========================================================================
    add_section_heading(doc, "Screen 3: Sector Leaders Near 52-Week Highs", space_before=8)
    add_body(doc, "Top-3 30-day S&P 500 sectors — XLC (+13.22%), XLK (+6.95%), XLI (+5.46%) vs SPY (+3.27%) — 179 SSGA holdings filtered for mcap ≥$5B, 50d ADV >1M, 30d & 3m return > sector ETF, close > rising 20d/50d SMAs, within 8% of 52wH, consolidating. As of ~12:37 PM ET (intraday). 13 passed all filters; 5 selected (+ MSI alternate).", bold_prefix="Criteria & As-Of: ")

    add_styled_table(
        doc,
        ["Ticker (ETF)", "Price", "30d / 3m vs ETF | Off 52wH", "Entry Zone", "Stop / Invalidation", "Target", "Next Earnings"],
        [
            ["CSCO (XLK)", "$132.77", "+34.30 / +39.31 pp | −0.90%", "$130.50–132.80 (or >133.97)", "<$128.90 (deep $125.60)", "$139.00", "Feb 10, 2027 (conf.)"],
            ["PANW (XLK)", "$499.39", "+34.52 / +47.66 pp | −1.48%", "$490.00–500.00 (or >506.91)", "<$478.50", "$534.50", "Feb 16, 2027 (est.)"],
            ["TKO (XLC)", "$227.27", "+7.18 / +20.18 pp | −0.15%", "$222.00–226.00 (or >227.64)", "<$219.90 (fail <$210)", "$240 (flag ~$245)", "Feb 24, 2027 (est.)"],
            ["VRSN (XLK)", "$342.19", "+0.91 / +33.84 pp | −0.49%", "$336.00–342.00 (or >343.88)", "<$329.00 (fail <$319.50)", "$356 (full $367.76)", "Feb 4, 2027 (est.)"],
            ["GD (XLI)", "$380.45", "+2.76 / +13.53 pp | −4.89%", "$375.00–381.00 (or >382.46)", "<$369.50 (fail <$352)", "$400.00 (52wH)", "Jan 27, 2027 (est.)"],
        ],
        col_widths=[0.82, 0.58, 1.58, 1.38, 1.24, 0.95, 0.95],
        font_size=7.3,
        alignments=[WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.RIGHT, WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.LEFT],
    )
    add_bullet(doc, "CSCO Watch-Outs: ", "Extended 13.6% above SMA20 (prefer pullback over chasing). Gross margin fell to 65.6% from 68.1% YoY on memory costs; avg analyst PT $127.91 is below market. Ex-div Jan 4 ($0.42).")
    add_bullet(doc, "PANW Watch-Outs: ", "10.7% above SMA20 (ATR14 $22.12 / 4.4%). Report cites Michael Burry short overhang (Dec 24). Pending Applied Compute and Terra/Clutch acquisitions.")
    add_bullet(doc, "TKO Watch-Outs: ", "~56x trailing P/E; Q3 revenue slightly missed ($1.36B vs $1.38B); Director Nick Khan sold 9,593 shares Dec 14; Seaport downgraded to Neutral ($214 PT). Dividend $0.80 payable Dec 30.")
    add_bullet(doc, "VRSN Watch-Outs: ", "Thin +0.91 pp 30-day lead over XLK; 50d ADV 1.02M is barely above the 1M floor. Renewal rate slipped to 74.3% vs 75.4% and FCF fell YoY. .web limited registration starts mid-Jan 2027.")
    add_bullet(doc, "GD Watch-Outs: ", "Estimated Q4 earnings (Jan 27 BMO) fall on FOMC decision day. Mission Systems dropped from Golden Dome software competition; Gulfstream G400/G300 certification timelines pushed without new dates; federal CR expires Mar 19, 2027.")
    add_body(doc, "MSI is closest alternate (−1.2% off high, 533.02–569.37 base, but +0.37 pp vs XLK 30d and 5d vol 1.13M). Other passers not picked: ANET (28% 10d vertical run), CDW (16% 10d range), GEN & VRSK (choppier bases), RTX (−6.9%) & GE (−7.2%) (further from highs), FOXA (+0.02 pp vs XLC). DIS lagged XLC (−1.33 pp); META SMA50 falling.", bold_prefix="Alternates & Exclusions: ", size=8.0, color=STEEL)

    # =========================================================================
    # SECTION 5: VALUE-QUALITY (RANKED BY FCF YIELD)
    # =========================================================================
    add_section_heading(doc, "Screen 4: Value-Quality (Ranked by FCF Yield)", space_before=8)
    add_body(doc, "US-listed, mcap $5B–$100B, Fwd P/E <18, FCF yield (TTM FCF/mcap) >5%, ROIC >15% (SA primary; Finviz where SA missing), YoY revenue >0 in each of last 3 reported quarters, ADV >1M; top 5 by FCF yield. As of ~12:34–12:39 PM ET (intraday). 51 of 173 in-band names passed; top 5 below.", bold_prefix="Criteria & As-Of: ")

    add_styled_table(
        doc,
        ["Ticker", "Price", "FCF Yield (SA/FV) | TTM FCF", "Fwd P/E | ROIC (SA/FV)", "Rev YoY (Q-1/Q-2/Q-3)", "Buyback Auth / Remaining", "Entry / Stop / Target / Earn."],
        [
            ["DINO", "$88.57", "21.55% / 21.53% | $3.27B", "4.82 / 5.96 | 31.9% / 23.5%", "+49.7 / +53.2 / +11.8%", "$1.5B (Aug '26); ~$493M left", "Not specified in screen"],
            ["MPC", "$366.01", "20.86% / 20.92% | $20.84B", "6.12 / 7.65 | 30.5% / 25.6%", "+60.9 / +53.7 / +8.8%", "+$5.0B (Nov '26) + $3.12B left", "Not specified in screen"],
            [("HIG*", True, AMBER_TEXT), "$129.16", "20.17% / 20.13% | $6.95B*", "9.75 / 9.53 | 19.5% / 19.8%", "+3.9 / +8.1 / +6.0%", "$4.2B (Jul '26); $4.37B left", "Not specified in screen"],
            [("ALL*", True, AMBER_TEXT), "$263.79", "19.72% / 19.52% | $12.73B*", "8.86 / 9.18 | 31.8% / 29.2%", "+0.5 / +11.8 / +3.0%", "New $5B (Dec 17) + $1.35B left", "Not specified in screen"],
            ["GDDY", "$105.41", "14.90% / 13.64% | $1.74B", "11.68 / 11.19 | 27.4% / 26.1%", "+6.1 / +6.6 / +6.1%", "$3.0B ($854M left) + $750M Dec", "Not specified in screen"],
        ],
        col_widths=[0.52, 0.56, 1.48, 1.34, 1.15, 1.45, 1.00],
        font_size=7.1,
        alignments=[WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.RIGHT, WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.RIGHT, WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.LEFT],
        row_highlights={2: (HEX_AMBER_BG, None), 3: (HEX_AMBER_BG, None)}
    )
    add_bullet(doc, "DINO & MPC Watch-Outs: ", "Refining cyclicality; both sit below SMA50 (DINO −10.4%, 3M RS −12.95 pp, RSI 46.6; MPC −7.2%, 3M RS −2.86 pp, RSI 48.5; MPC mcap $99.63B is just under $100B cap). ROIC definitions diverge materially between SA and Finviz.")
    add_bullet(doc, "HIG & ALL Watch-Outs (*Insurer FCF Caveat): ", "Operating cash flow for insurers includes premium float, so FCF yield overstates owner cash generation vs industrials. HIG EDGAR shows $7.03B (Q3 capex not tagged separately) and trades below all SMAs (1M RS −9.39 pp). ALL Q-1 revenue growth slowed to +0.54%, though price is above all SMAs (3M RS +20.03 pp).", flag_color=AMBER_TEXT)
    add_bullet(doc, "GDDY Watch-Outs: ", "Dec 2026 $750M concurrent buyback (7.46M sh @ $100.47) was funded by $2.53B convertible notes (8-K Dec 11). Trades just below SMA50 ($106.51; 3M RS +12.65 pp).")
    add_body(doc, "Next passers below GDDY: EXPE (13.49%), PYPL (13.19%), GFI (13.17%), ADBE (13.01%). Near misses: PBR/PBR-A ($101.1–101.3B cap > $100B), SQM (917K ADV < 1M), AMP (553K ADV < 1M; SA ROIC 3.18% vs FV 38.18%), EQH/ACGL/CVE/APA (negative quarterly rev YoY), FIS & MET (ROIC < 15%).", bold_prefix="Near Misses & Exclusions: ", size=8.0, color=STEEL)

    # =========================================================================
    # SECTION 6: MOMENTUM BREAKOUT NEAR HIGHS
    # =========================================================================
    add_section_heading(doc, "Screen 5: Momentum Breakout Near Highs", space_before=8)
    add_body(doc, "US-listed common/ADRs (5,743 symbols), mcap >$2B, ADV20 >1M (ending Dec 23), within 5% of 52wH, beat SPY over 1M (21d) and 3M (63d), Dec 23 relative volume ≥1.5x prior-20 avg. As of 12:41–12:44 PM ET (intraday). 125 passed price/RS/ADV; only 1 passed rel vol + cap.", bold_prefix="Criteria & As-Of: ")

    add_styled_table(
        doc,
        ["Ticker", "Price", "Off 52wH", "RS 1M / 3M vs SPY", "Dec 23 Rel Vol (ADV20)", "Entry / Stop / Target", "Key Event Date"],
        [
            [("SGRY (Arb)", True, AMBER_TEXT), "$27.68", "−0.72% ($27.88)", "+0.32 / +96.4 pts", "2.56x (3.95M; ADV 1.67M)", "Deal-driven ($25 cash / $28 bid)", "Jan 25, 2027 (vote)"],
        ],
        col_widths=[0.82, 0.58, 0.95, 1.15, 1.38, 1.62, 1.00],
        font_size=7.4,
        alignments=[WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.RIGHT, WD_ALIGN_PARAGRAPH.RIGHT, WD_ALIGN_PARAGRAPH.RIGHT, WD_ALIGN_PARAGRAPH.RIGHT, WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.LEFT],
        row_highlights={0: (HEX_AMBER_BG, None)}
    )
    add_bullet(doc, "SGRY Watch-Outs (Merger-Arb, Not Organic Momentum): ", "HealthSpan Partners amended cash merger is $25.00/sh (+10%/yr ticking fee after Mar 1, 2027, max $26.61); unsolicited non-binding third-party proposal at $28.00/sh (not deemed superior). Price ($27.68) sits +10.7% above the $25 deal and 1.1% below $28, pricing a higher bid. Definitive proxy filed Dec 23; special meeting Jan 25, 2027; close expected end of Jan. RSI14 72.6, ATR14 $0.46. Q3 rev −0.8% YoY, net loss $21.1M.", flag_color=AMBER_TEXT)
    add_body(doc, "Liquid near misses failing Dec 23 rel vol <1.5x: CSCO ($132.69, −0.95%, +38.3/+28.5 pts RS, 1.41x vs 20d [1.73x vs 50d]), CRCT ($10.685, 1.23x), BB ($13.075, 1.20x), LSCC ($185.74, 1.05x). Excluded on <$2B cap: WEN ($1.86B, 1.63x rv), ELOG ($37M, 1.68x rv), BMBL ($0.93B, pinned to $6.05 Ithaca deal). VRNS ($49.75 Proofpoint cash deal, 1M RS −1.8 pts) and RNW (0.45x Dec 23 rv) also failed.", bold_prefix="Near Misses & Exclusions: ", size=8.0, color=STEEL)

    # =========================================================================
    # SECTION 7: BEAT-AND-RAISE + EARNINGS GAP
    # =========================================================================
    add_section_heading(doc, "Screen 6: Beat-and-Raise + Earnings Gap", space_before=8)
    add_body(doc, "US stocks >$2B cap, ADV >1M (63d), reported in last 14 trading days (Dec 4–23, 2026; ~57 names screened), beat consensus EPS & revenue, raised full-year guidance (verified on EDGAR 8-K Ex. 99.1), gapped up on ≥2x 50d volume, holding above earnings-day (ED) low. As of 12:45 PM ET (intraday). 4 ranked passers + 5th qualifier (PAYX).", bold_prefix="Criteria & As-Of: ")

    add_styled_table(
        doc,
        ["Ticker", "Price", "Report | EPS / Rev Beat", "FY Guidance Raise", "Gap | ED Vol", "ED Low (Key Level)", "Next Earnings (Prior Yr)"],
        [
            ["JBL", "$300.80", "Dec 16 BMO | +22.5% / +14.0%", "FY27 rev $44.5B→$50.4B; EPS $17.55→$22.25", "+20.8% | 3.83x", "$266.72 (+12.8% above)", "~Mid-Mar 2027 (Mar 18)"],
            ["AVAV", "$136.03", "Dec 8 AMC | +111.9% / +7.8%", "FY27 rev $2.125–2.225B→$2.175–2.275B; EPS →$3.50–3.82", "+18.2% | 6.27x", "$121.05 (+12.4% above)", "~Early/Mid-Mar (Mar 10)"],
            ["NAVN", "$32.64", "Dec 8 AMC | +33% / +7.5%", "FY27 rev $927–933M→$963–965M; op inc →$100–101M", "+15.1% | 4.86x", "$32.17 (+1.5% above)", "~Late Mar 2027 (Mar 25)"],
            ["CHWY", "$26.90", "Dec 9 BMO | +1.3% / +1.0%", "FY26 sales $13.46–13.57B→$13.56–13.59B; EBITDA →6.75–6.8%", "+20.1% | 6.61x", "$24.40 (+10.2% above)", "~Late Mar 2027 (Mar 25)"],
            ["PAYX (5th)", "$112.83", "Dec 22 BMO | +1.6% / +0.4%", "FY27 adj EPS gr 7–9%→8–9% (rev unch 5–6%)", "+2.9% | 2.13x", "$107.40 (+5.1% above)", "Not posted"],
        ],
        col_widths=[0.62, 0.56, 1.48, 1.98, 0.86, 1.00, 1.00],
        font_size=7.0,
        alignments=[WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.RIGHT, WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.RIGHT, WD_ALIGN_PARAGRAPH.RIGHT, WD_ALIGN_PARAGRAPH.LEFT],
    )
    add_bullet(doc, "Watch-Outs: ", "Formal entry/target levels not specified in screen file; ED low is the structural invalidation floor. AVAV consensus varied slightly by source ($0.42 primary vs Digrin $0.40, Barron's $0.44). NAVN sits just $0.47 above its $32.17 ED low and had wide EPS consensus dispersion ($0.12 vs AlphaStreet $0.04, TheFly −$0.06). CHWY's +20.1% gap is large relative to its +1.3%/+1.0% beat and modest guide raise. PAYX is the weakest catalyst (low-end EPS growth tweak only).")
    add_body(doc, "SUNB (+4.9% gap, 1.19x vol) & CTAS (+2.0%, 1.50x) failed 2x volume. BB beat/raised but gapped down −2.5% (closed +8.6%). CIEN gapped −6.5% & missed EPS. ORCL (+4.5%, 2.76x) reaffirmed FY27, no raise. ACN (+2.8%, 2.07x) cut EPS guide on FX. KMX (+7.2%, 3.06x) had no FY raise. CCL/ABM/NDSN/BIRK/TOL gave initial FY outlooks. SNPS (+7.4%, 2.06x) broke below ED low ($428.21 vs $437.24). WOR (+15.1%, 4.90x) failed ADV (~0.30M < 1M).", bold_prefix="Near Misses & Exclusions: ", size=8.0, color=STEEL)

    # =========================================================================
    # SECTION 8: STAGE 2 PULLBACK BUY-ZONE
    # =========================================================================
    add_section_heading(doc, "Screen 7: Stage 2 Pullback Buy-Zone", space_before=8)
    add_body(doc, "Growth & Industrials >$2B cap, ADV >1M (479 Finviz names, 458 matched to 2y Yahoo history), Stage 2 (close > rising SMA50 & SMA200), pulled back 5–12% from 11-session high (Dec 10–24) on declining full-session volume (<20d & <50d avg), no recent downgrades. As of 12:43–12:45 PM ET (intraday). Pass count: 5 (1 liquidity flag, 1 quant-downgrade flag).", bold_prefix="Criteria & As-Of: ")

    add_styled_table(
        doc,
        ["Ticker", "Price", "Off High | Pullback Vol (20d/50d)", "RS 1M / 3M", "Entry / Support Zone", "Stop", "Target", "Next Earnings"],
        [
            [("DUOL*", True, CRIMSON), "$169.16", "−7.05% ($182) | 0.62x / 0.48x", "+12.3 / +22.1 pp", "$163.90–168.00 (in zone)", "<$159.50", "$182 (str $192.92)", "Feb 25, 2027"],
            ["FROG", "$117.06", "−5.69% ($124.12) | 0.55x / 0.63x", "+9.1 / +35.4 pp", "$114.00–115.50", "<$111.50", "$124.12 (52wH)", "Feb 11, 2027 AMC"],
            ["CHYM", "$34.12", "−6.74% ($36.58) | 0.81x / 0.94x", "+1.1 / +31.6 pp", "$32.70–33.30 (wait dip)", "<$32.00", "$36.94 (52wH)", "Feb 24, 2027"],
            [("GEO†", True, AMBER_TEXT), "$33.09", "−5.94% ($35.18) | 0.79x / 0.82x", "+8.6 / +10.2 pp", "$32.60–33.30 (in zone)", "<$31.90", "$35.18 (52wH)", "Feb 11, 2027"],
            ["BOX", "$46.04", "−5.61% ($48.78) | 0.84x / 0.95x", "−2.6 / +50.9 pp", "$44.25–45.45 (wait dip)", "<$43.50", "$51.09 (1st $48.78)", "Mar 2, 2027"],
        ],
        col_widths=[0.56, 0.56, 1.56, 0.92, 1.24, 0.62, 1.04, 1.00],
        font_size=7.2,
        alignments=[WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.RIGHT, WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.RIGHT, WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.LEFT],
        row_highlights={0: (HEX_RED_BG, None), 3: (HEX_AMBER_BG, None)}
    )
    add_bullet(doc, "DUOL Watch-Outs (*LIQUIDITY FLOOR FLAG): ", "20-day avg volume is 0.98M (just under 1M floor; 50d avg is 1.26M, which passed Finviz). Proposed securities class action over AI/ads push (early Dec); BofA Underperform reiterated Nov 5.", flag_color=CRIMSON)
    add_bullet(doc, "FROG Watch-Outs: ", "Dec 7–11 −13.7% drop coincided with two directors disclosing sales (further insider selling is headline risk). Dec 18 gap ($118.85–119.52) already filled.")
    add_bullet(doc, "CHYM Watch-Outs: ", "Above buy zone now; new CFO Adam Meister starts Jan 20, 2027; director sold 225,000 sh Dec 17; Dec 18 op-ex printed 1.67x volume.")
    add_bullet(doc, "GEO Watch-Outs (†Downgrade Flag): ", "Quant rating services cut GEO to Hold: Weiss Ratings (Dec 17, B-→C+) and Wall Street Zen (Dec 12). No sell-side broker downgrade (Texas Capital maintained Buy, PT $39 Dec 10). Federal detention policy/budget headline risk.", flag_color=AMBER_TEXT)
    add_bullet(doc, "BOX Watch-Outs: ", "Negative 1M RS (−2.6 pp) and slightly below SMA20 ($46.68); above buy zone now. RBC maintains Sell rating ($35 PT).")
    add_body(doc, "PCOR (pullback vol 0.99x, not clearly declining), DBX (right on SMA50, Citi Sell), VIK (initial drop 1.53x vol, travel), DOCU (−4.72% < 5%), SPOT (−4.9%, Swedish), STGW (lower high), U/ZETA/CMG/LION (heavy pullback vol), PSN/FFIV/GTLB/PINS/NCLH/ACM/UAL (not Stage 2), QNT/AVEX (<200 bars), SN (high older than 2 wks).", bold_prefix="Near Misses & Exclusions: ", size=8.0, color=STEEL)

    # =========================================================================
    # SECTION 9: GARP + MOAT
    # =========================================================================
    add_section_heading(doc, "Screen 8: GARP + Moat", space_before=8)
    add_body(doc, "Leading 90-day sectors vs SPY (10 of 11 sectors; only XLK −10.24 pts excluded), US stocks ≥$2B cap, ADV20 >1M, Finviz PEG <1.5, D/E <0.5, consensus FY26E & FY27E EPS growth >15% (verified on Yahoo & stockanalysis). As of ~12:50 PM ET (intraday). 9 finalists carded (out of 61 pre-filtered).", bold_prefix="Criteria & As-Of: ")

    add_styled_table(
        doc,
        ["Ticker (Sector)", "Price", "PEG (FV) | D/E", "EPS Gr FY26E / 27E", "Entry Zone", "Stop / Inval.", "Target", "Next Earnings"],
        [
            ["MGNI (Comm)", "$33.18", "1.06 | 0.43", "+34.5% / +16.9%", "$31.80–32.50 (or >33.90)", "<$29.70 (<29.77)", "$37.50", "Not posted"],
            ["NUE (Matls)", "$275.55", "0.28 | 0.31", "+163.6% / +23.8%", "$266–272 (or >276)", "<$258 (<259)", "$287.70 / $300", "Jan 27, 2027"],
            ["LFST (Health)", "$14.80", "0.32 | 0.32", "+111.4% / +16.1%", "$14.45–14.75", "<$13.85 (<13.90)", "$15.66 / $17", "Not posted"],
            ["NBIX (Health)", "$164.72", "0.46 | 0.10", "+65.7% / +16.1%", "$160–164 (or >170)", "<$157.50 (<158)", "$177.60 / $186", "Not posted"],
            [("ARXS* (Ind)", True, AMBER_TEXT), "$56.65", "0.53 | 0.34", "n/a* / +26.4%", "$55.00–56.20", "<$52.40 (<52)", "$61.50", "Not posted"],
            ["AAON (Ind)", "$87.59", "0.43 | 0.40", "+112.2% / +36.8%", "$85.00–87.50", "<$81.00 (<84.50)", "$94.40 / $100", "Not posted"],
            ["FLR (Ind)", "$51.85", "0.82 | 0.41", "+24.0% / +18.8%", "$50.50–51.50", "<$48.00 (<48.20)", "$58.35", "Not posted"],
            ["CSGP (RE)", "$32.01", "0.51 | 0.15", "+61.3% / +25.8%", ">$34.00 or $30.50–31", "<$29.20 (<29.27)", "$35.60 / $38", "Not posted"],
            [("MWH* (Util)", True, AMBER_TEXT), "$29.60", "0.42 | 0.14", "n/a* / +82.6%", "$28–29 (or >30)", "<$26.00 (<26.10)", "$32.66", "Not posted"],
        ],
        col_widths=[0.88, 0.56, 0.78, 1.05, 1.32, 1.00, 1.05, 0.86],
        font_size=7.1,
        alignments=[WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.RIGHT, WD_ALIGN_PARAGRAPH.RIGHT, WD_ALIGN_PARAGRAPH.RIGHT, WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.LEFT],
        row_highlights={4: (HEX_AMBER_BG, None), 8: (HEX_AMBER_BG, None)}
    )
    add_bullet(doc, "MGNI: ", "Extended ~9% above SMA20; highest PEG (1.06) & lowest FY27E growth (16.9%); harder 2027 ex-political comps; Google/Amazon DSP pressure.")
    add_bullet(doc, "NUE: ", "Cyclical steel rebound (Q4 volumes lower; Q3 missed by $0.03); Basic Materials 9th of 11 on 90d RS; Yahoo PEG 3.76 vs Finviz 0.28. CEO transition May 1, 2027.")
    add_bullet(doc, "LFST: ", "Heavy sponsor supply (~95M sh in two recent secondaries); two directors resigning Dec 31, 2026; Fwd P/E ~59; FY27E growth 16.1% barely clears bar.")
    add_bullet(doc, "NBIX: ", "Below SMA20 ($165.99) with −2.1 pts 1M RS; binary 2027 Phase 3 readouts (depression, schizophrenia); Yahoo PEG 2.94 vs Finviz 0.46.")
    add_bullet(doc, "ARXS (*FY26 unverifiable): ", "No prior-year base on Yahoo/SA (only Finviz shows +256%); 2026 IPO with short history; Arcline sponsor selling down (17.1M sh @ $52 Dec 9, 8.48M more to distribute); Fwd P/E 40–45, Debt/EBITDA 3.10.", flag_color=AMBER_TEXT)
    add_bullet(doc, "AAON: ", "Restated Q1/Q2 2026 results & disclosed material weakness in internal controls (Nov 9 8-K); below SMA200 ($94.43); ADV20 1.11M barely above 1M floor.")
    add_bullet(doc, "FLR: ", "Q3 EPS missed (−3.3%), adj. EBITDA margin fell to 3.8% (from 4.8%), FY26 guide affirmed not raised; recurring project-charge risk (Q1 −77% miss); 10.3% short interest.")
    add_bullet(doc, "CSGP: ", "Down ~55% YoY; sold off on Q3 beat; below SMA200 ($32.60), −4.8 pts 1M RS; Homes.com spend & weak $37M Q3 net new bookings.")
    add_bullet(doc, "MWH (*FY26 unverifiable): ", "No prior-year base on Yahoo/SA (only Finviz shows +39%); below SMA200 ($29.99); gross margin fell 19.7%→17.8%; 10M-share offering Dec 7; solar/tariff policy risk.", flag_color=AMBER_TEXT)
    add_body(doc, "Weaker-trend qualifiers not carded: DASH, IVZ, Z, RSI, SHOO, CLOV ($3.94), CORT, CLBK, VLY, NESR, NOV, WTTR, FCX, STLD, KNX, KTOS, SYM. Exclusions: CART (DoorDash $65 merger-arb), META (source conflict: SA FY26E −1.08% vs Yahoo +23.4%), XLK (only lagging sector), 26 names <1M ADV (STRL, FIX, GNRC, CRS, POWL, EME, HQY, etc.), growth fails (CALY, PGNY, PRVA, SF, CTVA).", bold_prefix="Other Qualifiers & Exclusions: ", size=8.0, color=STEEL)

    # =========================================================================
    # SECTION 10: TIGHT-BASE CONSOLIDATION BREAKOUT (Keep in Portrait before Landscape Dividend)
    # =========================================================================
    add_section_heading(doc, "Screen 9: Tight-Base Consolidation Breakout", space_before=8)
    add_body(doc, "US stocks $2B–$50B cap (1,032 names), ADV >1M, 3M gain ≥20% (163 names), 10–25 session base ending Dec 24 with width <10%, close within ~3% of range high, deal-pinned targets excluded. As of Dec 24, 2026 closing prices (refreshed after 1:01 PM ET). Pass count: 8 (ranked by base quality).", bold_prefix="Criteria & As-Of: ")

    add_styled_table(
        doc,
        ["Ticker", "Close", "3M Gain | Base (Sess / Width)", "Base Vol vs Prior 20", "Trigger / Entry", "Stop (Inval.)", "Target (R:R)", "Next Earnings"],
        [
            ["YUMC", "$52.92", "+30.8% | 21d / 7.0% (−1.7%)", "0.93x (2H 0.51x)", "$53.85 / 53.85–54.40", "$51.20 (50.31)", "$57.37 (1.33)", "Feb 3, 2027"],
            ["TSN", "$63.65", "+25.0% | 23d / 6.2% (−2.1%)", "0.91x", "$64.99 / 64.99–65.80", "$61.95 (61.17)", "$68.79 (1.25)", "Feb 1, 2027"],
            ["YUM", "$167.83", "+21.1% | 22d / 6.0% (−2.2%)", "0.83x (2H 1.51x)", "$171.66 / 171.66–173.40", "$161.97", "$181.32 (1.00)", "Feb 3, 2027"],
            ["WMG", "$34.46", "+27.0% | 24d / 9.0% (−0.5%)", "0.87x", "$34.63 / 34.63–35.00", "$32.33 (31.77)", "$37.47 (1.23)", "Feb 4, 2027"],
            ["JAN", "$36.65", "+21.9% | 16d / 8.9% (−0.2%)", "0.65x", "$36.72 / 36.72–37.10", "$34.32 (33.72)", "$39.70 (1.24)", "Feb 25, 2027 (est.)"],
            ["HTHT", "$53.48", "+27.3% | 25d / 8.4% (−2.7%)", "0.97x", "$54.95 / 54.95–55.50", "$50.79 (50.66)", "$59.22 (1.03)", "Mar 24, 2027 (est.)"],
            ["VRDN", "$40.70", "+98.8% | 17d / 9.5% (−1.8%)", "0.62x", "$41.45 / 41.45–41.90", "$39.04 (37.83)", "$45.05 (1.49)", "Feb 25, 2027 (est.)"],
            ["SNN", "$32.41", "+20.4% | 25d / 8.8% (0.0%)", "0.80x", "$32.42 / 32.42–32.75", "$30.93 (29.79)", "$35.03 (1.75)", "Mar 1, 2027 (est.)"],
        ],
        col_widths=[0.52, 0.54, 1.50, 0.92, 1.24, 0.88, 0.96, 0.94],
        font_size=7.0,
        alignments=[WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.RIGHT, WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.RIGHT, WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.LEFT],
    )
    add_bullet(doc, "YUMC: ", "China consumer/policy headline risk; 52wH $58.39 just above measured target.")
    add_bullet(doc, "TSN: ", "FY27 sales guided down 3.5–5.5%; beef segment loss widened 86% to $514M; Nov 20 high $65.75 sits just above $64.99 trigger (clean breakout needs $65.76); USDA meatpacking review.")
    add_bullet(doc, "YUM: ", "No fresh Dec catalyst (trend continuation); 2nd-half base volume jumped 1.51x on Dec 16–18 selloff (Dec 18: 4.68M sh).")
    add_bullet(doc, "WMG: ", "Upward-drifting base; 52wH resistance at $35.42 comes before $37.47 target.")
    add_bullet(doc, "JAN: ", "Listed Mar 20, 2026 (194 sessions, SMA200 is full-history avg); rate-sensitive senior-housing REIT (CPI/FOMC sensitive); follow-on equity offering risk after Nov secondary.")
    add_bullet(doc, "HTHT: ", "ADR; China travel/macro headline risk; 52wH $56.64 overhead; Dec 24 half-day vol was 0.23M.")
    add_bullet(doc, "VRDN: ", "Biotech binary risk — subcutaneous BLA targeted Q1 2027 (could land inside hold); extended +79.8% above SMA200.")
    add_bullet(doc, "SNN: ", "ADR; weak catalyst (Q3 underlying growth 3.4%, FY26 outlook cut to ~3%); rising channel (net +8.5%) rather than flat base; barely cleared 20% 3M bar.")
    add_body(doc, "PFGC (−3.2% off high, >3% limit), VLTO/EIX/OUT (volume did not contract; EIX & ROL below SMA200), ALC & VRSK (V-shaped recoveries), MBGL (10.9% width). Deal-pinned targets excluded: CART (DoorDash), INSM (Sanofi), PTC (Schneider), BILL, ADT, BRZE (Salesforce), OPCH, LIND, MOD/Modexus (Samsung), RYTM (AstraZeneca), RXO (C.H. Robinson), SGRY (cited here as UnitedHealth bid; see Momentum Breakout for HealthSpan proxy details).", bold_prefix="Near Misses & Exclusions: ", size=8.0, color=STEEL)

    # =========================================================================
    # SECTION 11 (LANDSCAPE): DIVIDEND GROWTH WITH FCF COVERAGE (FULL 32-NAME TABLE)
    # =========================================================================
    sec_land = doc.add_section(WD_SECTION.NEW_PAGE)
    sec_land.orientation = WD_ORIENT.LANDSCAPE
    sec_land.page_width = Inches(11.0)
    sec_land.page_height = Inches(8.5)
    sec_land.top_margin = Inches(0.42)
    sec_land.bottom_margin = Inches(0.42)
    sec_land.left_margin = Inches(0.45)
    sec_land.right_margin = Inches(0.45)
    configure_header_footer(sec_land, suppress_first=False)

    add_section_heading(doc, "Screen 10: Dividend Growth with FCF Coverage (Full 32-Name Table)", space_before=0)
    add_body(
        doc,
        "US Dividend Aristocrat (25+ yrs) or Champion/Contender (10+ yrs), EPS payout <60%, yield 3–6%, mcap >$2B, ADV20 >1M; TTM FCF (OCF − capex) tested vs TTM common dividends. "
        "As of ~12:55 PM ET (intraday). Pass count: 32 — 7 FAIL FCF coverage (red rows: EIX, RF, DKS, ADM, SRE, ED, LNT), 3 carry one-time-gain payout caveats (amber rows: KMB, MKC, MDT), and 3 fail the owner's 1M floor on 50-day ADV (PB, UBSI, SSB). "
        "Momentum note: only HPQ (+15.35 pts), DOX (+9.90 pts), and EIX (+1.15 pts) have positive 1M RS vs SPY; regional banks sold off sharply in Dec (KBE/KRE down up to 12.7% on CRE stress).",
        bold_prefix="Criteria, As-Of & Flags: ",
        size=8.0
    )

    div_headers = [
        "#", "Ticker", "Price", "Mkt Cap", "ADV20 (50d)", "Yrs", "Yield", "Payout (EPS)", "TTM FCF / Div ($M)", "Cov. & Flag", "Entry Zone", "Stop", "Target", "Next Earnings"
    ]
    # Usable width = 10.10 inches
    div_widths = [0.24, 0.48, 0.54, 0.58, 0.88, 0.44, 0.48, 0.84, 0.96, 1.10, 0.96, 0.58, 1.02, 0.90]
    div_aligns = [
        WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.RIGHT, WD_ALIGN_PARAGRAPH.RIGHT,
        WD_ALIGN_PARAGRAPH.RIGHT, WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.RIGHT, WD_ALIGN_PARAGRAPH.RIGHT,
        WD_ALIGN_PARAGRAPH.RIGHT, WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.LEFT,
        WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.LEFT
    ]

    div_rows = [
        ["1", ("EIX", True, CRIMSON), "$64.71", "$24.9B", "3.34M", "10 (23)", "5.74%", "39.57%", "−132 / 1,332", ("−0.10x FAIL FCF", True, CRIMSON), "$61–63", "<$60.50", "$66.83 / $75.30", "Unposted (Oct 29)"],
        ["2", "TROW", "$95.18", "$20.3B", "1.85M", "40", "5.46%", "52.69%", "1,598 / 1,141", "1.40x ok", "$95–98 (or >98.65)", "<$89.50", "$102.86 / $107", "Feb 3, 2027"],
        ["3", "PRU", "$111.35", "$38.3B", "1.86M", "17", "5.01%", "51.01%", "10,606* / 1,954", "5.43x* OCF only", "$108–111", "<$102.62", "$116.64 / $122.87", "Feb 2, 2027"],
        ["4", ("KMB", True, AMBER_TEXT), "$103.22", "$63.0B", "9.69M", "54", "4.99%", ("51.7% (cont ~95%)", True, AMBER_TEXT), "1,944 / 1,686", ("1.15x thin; caveat", True, AMBER_TEXT), "$101–103", "<$100.80", "$107.21 / $111.71", "Jan 26, 2027"],
        ["5", "AUB", "$32.79", "$4.6B", "1.35M", "15", "4.89%", "43.68%", "549 / 211", "2.60x ok", "$31.50–32.80", "<$31.10", "$33.98 / $36.93", "Jan 21, 2027"],
        ["6", ("RF", True, CRIMSON), "$24.52", "$20.9B", "12.26M", "13", "4.88%", "47.08%", "902* / 919", ("0.98x* FAIL OCF", True, CRIMSON), "$23.20–24.50", "<$23.15", "$25.32 / $27.04", "Jan 22, 2027"],
        ["7", "DOX", "$47.22", "$4.8B", "1.63M", "13", "4.82%", "48.63%", "562 / 234", "2.41x ok", "$45–47 (or >48.83)", "<$42.70", "$48.83 / $57.08", "Feb 3, 2027"],
        ["8", "SFNC", "$17.95", "$2.6B", "2.28M", "14", "4.80%", "48.08%", "324 / 124", "2.61x ok", "$17.30–18.00", "<$17.25", "$19.16 / $21.44", "Jan 19, 2027"],
        ["9", "BMY", "$56.50", "$115.2B", "15.62M", "19", "4.51%", "56.28%", "9,286 / 5,119", "1.81x ok", "$53–56.50", "<$52.50", "$59.06 / $60.55", "Feb 2, 2027"],
        ["10", "OZK", "$44.17", "$4.8B", "1.53M", "28", "4.44%", "32.83%", "809 / 206", "3.94x ok", "$42.50–44.20", "<$42.00", "$47.74 / $49.69", "Jan 19, 2027"],
        ["11", ("MKC", True, AMBER_TEXT), "$47.98", "$12.9B", "5.11M", "39", "4.25%", ("36.9% (ex-gn ~80%)", True, AMBER_TEXT), "926 / 508", ("1.82x; caveat", True, AMBER_TEXT), "$46.80–48.00", "<$44.80", "$50.60 / $51.41", "Jan 21, 2027"],
        ["12", "BBY", "$92.42", "$19.3B", "3.19M", "21", "4.15%", "54.73%", "2,130 / 805", "2.65x ok", "$90–92.50", "<$89.90", "$98.20 / $107.54", "~Early Mar"],
        ["13", ("PB‡", True, CRIMSON), "$62.64", "$7.5B", ("1.11M (50d 0.98M)", True, CRIMSON), "18", "4.09%", "46.88%", "706 / 249", "2.84x ok (vol‡)", "$61.20–62.70", "<$61.10", "$65.49 / $68.83", "Jan 27, 2027"],
        ["14", "FAF", "$59.93", "$6.1B", "1.06M", "15", "4.07%", "34.40%", "806 / 168", "4.79x ok", "$57.50–60.00", "<$57.00", "$63.44 / $66.73", "Feb 10, 2027"],
        ["15", ("DKS", True, CRIMSON), "$126.42", "$10.6B", "2.20M", "11", "3.94%", "48.34%", "372 / 443", ("0.84x FAIL FCF", True, CRIMSON), "$126–131", "<$120.10", "$137.34 / $141.20", "~Early Mar"],
        ["16", "PNC", "$202.71", "$80.7B", "2.27M", "15", "3.94%", "42.59%", "7,897* / 2,872", "2.75x* OCF only", "$195–203", "<$188.60", "$205.46 / $217.19", "Jan 15, 2027"],
        ["17", "ASB", "$25.88", "$4.8B", "1.92M", "14", "3.86%", "34.57%", "853 / 171", "4.98x ok", "$25.00–25.90", "<$24.70", "$26.84 / $28.80", "Jan 21, 2027"],
        ["18", "HPQ", "$33.03", "$29.4B", "12.76M", "10", "3.73%", "47.33%", "3,185 / 1,095", "2.91x ok", "$30.50–31.50", "<$29.90", "$34.27 / $36.23", "~Late Feb"],
        ["19", ("UBSI‡", True, CRIMSON), "$41.65", "$5.6B", ("1.11M (50d 0.96M)", True, CRIMSON), "37", "3.65%", "41.29%", "550 / 212", "2.60x ok (vol‡)", "$40.00–41.70", "<$39.95", "$42.99 / $45.88", "Jan 21, 2027"],
        ["20", "HOMB", "$25.74", "$5.1B", "1.76M", "12", "3.57%", "37.65%", "478 / 171", "2.80x ok", "$25.00–25.75", "<$24.85", "$26.67 / $28.46", "Jan 20, 2027"],
        ["21", "FITB", "$47.24", "$42.8B", "7.04M", "15", "3.55%", "57.86%", "2,775 / 1,410†", "1.97x ok†", "$45.00–47.25", "<$44.40", "$48.02 / $50.89", "Jan 19, 2027"],
        ["22", "FFIN", "$25.28", "$3.6B", "1.49M", "15", "3.47%", "43.57%", "328 / 113", "2.89x ok", "$24.80–25.30", "<$24.75", "$26.74 / $28.85", "Jan 21, 2027"],
        ["23", "ZION", "$56.41", "$8.2B", "2.01M", "13", "3.40%", "23.56%", "2,127 / 272", "7.82x ok", "$54.00–56.50", "<$53.00", "$57.78 / $62.01", "Jan 19, 2027"],
        ["24", "CVX", "$209.79", "$409.5B", "7.98M", "39", "3.39%", "52.27%", "34,074 / 13,916", "2.45x ok", "$200–207", "<$190.40", "$217.83 / $236.48", "Jan 29, 2027"],
        ["25", ("ADM", True, CRIMSON), "$61.89", "$29.5B", "3.81M", "53", "3.35%", "40.62%", "346 / 1,008", ("0.34x FAIL FCF", True, CRIMSON), "$60.50–62.00", "<$60.45", "$63.68 / $69.12", "Feb 2, 2027"],
        ["26", ("SRE", True, CRIMSON), "$79.24", "$51.9B", "5.32M", "15", "3.32%", "56.30%", "−4,869 / 1,653", ("−2.95x FAIL FCF", True, CRIMSON), "$76.50–79.30", "<$75.90", "$82.63 / $87.28", "~Late Feb"],
        ["27", ("MDT", True, AMBER_TEXT), "$94.25", "$115.5B", "9.11M", "50", "3.06%", ("55.5% (ex-gn ~79%)", True, AMBER_TEXT), "7,006 / 3,661", ("1.91x; caveat", True, AMBER_TEXT), "$90–93", "<$89.50", "$96.55 / $106.20", "~Mid-Feb"],
        ["28", "DLB", "$50.71", "$4.7B", "1.13M", "11", "3.05%", "57.78%", "360 / 136", "2.64x ok", "Hold >50.65/>54.08", "<$48.20", "$54.08 / $58.55", "Jan 28, 2027"],
        ["29", "ACN", "$225.27", "$132.6B", "6.06M", "10 (20)", "3.04%", "48.61%", "10,896 / 3,984", "2.73x ok", "$211–220", "<$210.50", "$240.29 / $265.05", "~Late Mar"],
        ["30", ("ED", True, CRIMSON), "$118.11", "$43.7B", "2.31M", "53", "3.02%", "56.80%", "−1,050 / 1,235", ("−0.85x FAIL FCF", True, CRIMSON), "$113–117", "<$112.90", "$122.64–122.75", "~Mid-Feb"],
        ["31", ("LNT", True, CRIMSON), "$71.36", "$18.5B", "2.44M", "22", "3.01%", "59.56%", "−1,463 / 543", ("−2.69x FAIL FCF", True, CRIMSON), "$68.50–71.00", "<$68.30", "$74.68 / $78.81", "~Mid-Feb"],
        ["32", ("SSB‡", True, CRIMSON), "$88.26", "$8.6B", ("1.02M (50d 0.87M)", True, CRIMSON), "14", "3.00%", "28.09%", "1,498 / 241", "6.21x ok (vol‡)", "$84.50–88.30", "<$84.05", "$91.75 / $99.52", "Jan 21, 2027"],
    ]

    div_highlights = {
        0: (HEX_RED_BG, None),   # EIX
        3: (HEX_AMBER_BG, None), # KMB
        5: (HEX_RED_BG, None),   # RF
        10: (HEX_AMBER_BG, None),# MKC
        14: (HEX_RED_BG, None),  # DKS
        24: (HEX_RED_BG, None),  # ADM
        25: (HEX_RED_BG, None),  # SRE
        26: (HEX_AMBER_BG, None),# MDT
        29: (HEX_RED_BG, None),  # ED
        30: (HEX_RED_BG, None),  # LNT
    }

    add_styled_table(
        doc, div_headers, div_rows,
        col_widths=div_widths,
        font_size=6.8,
        alignments=div_aligns,
        row_highlights=div_highlights,
        pad_v=18, pad_h=30
    )

    add_body(
        doc,
        "*PRU, RF, PNC do not report capex separately (FCF shown as OCF upper bound). †FITB uses total dividends paid incl. preferred. ‡PB (50d 0.98M), UBSI (50d 0.96M), SSB (50d 0.87M) pass ADV20 >1M but fail the owner's 1M floor on 50-day avg. TTM ends Sep 30, 2026 except BBY/DKS/HPQ (Oct 31), MDT (Oct 30), DLB (Sep 25), MKC (Aug 31), ACN (Nov 30).",
        size=7.2, color=STEEL, italic=True, space_after=2.5
    )
    add_bullet(doc, "Key Dividend Watch-Outs: ", "EIX (SCE Eaton Fire claim deadline Dec 31, ex-div Jan 7); KMB (Kenvue closed Nov 2, share count 333M→613.7M, $1.395B disc-ops gain inflated GAAP EPS, cont. payout ~95%); MKC (UK CMA concerns on $65B Unilever Foods merger, $886M Q1 gain, ex-gain payout ~80%, ex-div Dec 28); MDT ($1.98B subsidiary sale gain, ex-gain payout ~79%); DOX (−44% on T-Mobile contract dispute, FY27 rev guided −14–18%, ex-div Dec 31); SFNC (Q4 credit loss provision $50–60M, weakest 1M tape −17.7%); BMY (Phase 3 LIBREXIA Stroke failed Dec 14, ex-div Dec 31); OZK (Citi flagged $915M loan); HPQ (strongest trend +18.2% 1M, JPM downgrade, extended at $33); ACN (FQ2 rev guide below consensus, ex-div Jan 13); ED (6M-sh offering @ $120.40); LNT (Jefferies downgrade); TROW (Nov AUM down to $1.79T, Mizuho Underperform).", size=7.6)
    add_body(doc, "GPC (GAAP payout 1,906% on Q4 '25 charge; adj. ~55–57%, FCF 1.32x; Q1 '27 split); SWK (60.3%), BF.B (60.5%), QSR (60.7%), EMN (62.6%/6.08%); high-yield/high-payout fails (MO, UPS, VZ, O, NKE, CLX, BEN, PEP); yield outside 3–6% (HRL, CBT, NEE, XEL, TGT, SYY); CMCSA (flat dividend since Apr '25); <1M ADV (WSBC, SR, NJR, INGR, CBU, INDB, CFR, SNA, WLY, TOWN, OTTR, NBTB); <$2B cap (TRN, FRME, HMN, JJSF, STBA); non-US (CNQ, MFC); delisted (AES).", bold_prefix="Near Misses & Exclusions: ", size=7.6, color=STEEL)

    # =========================================================================
    # SECTION 12 (PORTRAIT): MACRO & EVENT CALENDAR
    # =========================================================================
    sec_end = doc.add_section(WD_SECTION.NEW_PAGE)
    sec_end.orientation = WD_ORIENT.PORTRAIT
    sec_end.page_width = Inches(8.5)
    sec_end.page_height = Inches(11.0)
    sec_end.top_margin = Inches(0.45)
    sec_end.bottom_margin = Inches(0.45)
    sec_end.left_margin = Inches(0.50)
    sec_end.right_margin = Inches(0.50)
    configure_header_footer(sec_end, suppress_first=False)

    add_section_heading(doc, "Macro & Earnings Event Calendar (Jan – Mar 2027)", space_before=0)
    add_body(doc, "Sorted chronologically. Bold rows mark major US macro catalysts; Reuters (Dec 24) notes CME FedWatch is largely pricing a 25 bp hike at the Jan 27 FOMC decision.", size=8.1, color=STEEL)

    cal_headers = ["Date (2027)", "Event / Tickers", "Screen(s)", "Notes"]
    cal_rows = [
        [("Jan 8 (Fri)", True, NAVY), ("US Employment / Jobs Report (Dec)", True, NAVY), "Macro (BLS)", "Key rate & equity volatility catalyst"],
        [("Jan 13 (Wed)", True, NAVY), ("US CPI (Dec)", True, NAVY), "Macro (BLS)", "Rate-sensitive REITs/utilities/banks exposed; ACN ex-div"],
        ["Jan 14–15", "PPI (Jan 14) & Retail Sales (Jan 15); PNC earnings (Jan 15)", "Macro / Dividend", "PNC is first big-bank report of season"],
        ["Jan 19 (Tue)", "SFNC, OZK, FITB, ZION", "Dividend", "Regional bank CRE credit & provision updates"],
        ["Jan 20 (Wed)", "HOMB; CHYM new CFO starts", "Dividend / Stage 2", "Adam Meister assumes CHYM CFO role"],
        ["Jan 21 (Thu)", "AUB, MKC, ASB, UBSI, FFIN, SSB", "Dividend", "Heavy regional-bank earnings slate + MKC"],
        ["Jan 22 (Fri)", "RF", "Dividend", "FCF/OCF coverage failure (0.98x)"],
        ["Jan 25 (Mon)", "SGRY Special Stockholder Meeting", "Momentum", "Vote on HealthSpan $25 cash merger (close est. end-Jan)"],
        [("Jan 26–27", True, NAVY), ("FOMC Meeting (Decision Jan 27, 2:00 PM ET)", True, NAVY), "Macro (Fed)", "CME FedWatch largely pricing +25 bp hike (Reuters Dec 24)"],
        ["Jan 26 (Tue)", "KMB", "Dividend", "First full quarter post-Kenvue acquisition close"],
        ["Jan 27 (Wed)", "GD (est. BMO), NUE (Q4 results), PB", "Sector / GARP / Div", "GD & NUE report on FOMC decision day"],
        ["Jan 28 (Thu)", "GDP / PCE (Macro); DLB earnings", "Macro / Dividend", "DLB sitting on 20-day low ($50.65)"],
        ["Jan 29 (Fri)", "CVX", "Dividend", "2027 capex guided $18.5–19.5B"],
        ["Feb 1 (Mon)", "TSN", "Tight-Base", "Watch beef margin & FY27 sales guide"],
        ["Feb 2 (Tue)", "PRU, BMY, ADM", "Dividend", "ADM FCF fail (0.34x); BMY post-LIBREXIA Stroke"],
        ["Feb 3 (Wed)", "YUMC, YUM, TROW, DOX", "Tight-Base / Div", "YUMC #1 tight base; DOX post-T-Mobile dispute"],
        ["Feb 4 (Thu)", "VRSN (Yahoo est.), WMG", "Sector / Tight-Base", "VRSN .web limited registration mid-Jan"],
        ["Feb 10 (Wed)", "CSCO (confirmed), FAF", "Sector / Dividend", "CSCO #1 sector leader; AI order update"],
        ["Feb 11 (Thu)", "FROG (AMC), GEO", "Stage 2", "FROG #2 Stage 2; GEO quant-downgrade flagged"],
        ["Mid-Feb (est.)", "MDT, ED, LNT", "Dividend", "Unposted; typical mid-Feb timing (ED/LNT FCF fail)"],
        ["Feb 16 (Tue)", "PANW (est.)", "Sector Leaders", "Q2 FY27; NGS ARR & pending M&A update"],
        ["Feb 24 (Wed)", "TKO (est.), CHYM, CRM (proj.)", "Sector / Stg 2 / OS", "TKO ATH leader; CRM oversold near miss"],
        ["Feb 25 (Thu)", "DUOL, JAN (est.), VRDN (est.)", "Stage 2 / Tight-Base", "VRDN Q1 '27 subQ BLA headline risk"],
        ["Late Feb (est.)", "HPQ, SRE", "Dividend", "Unposted; typical late-Feb timing (SRE FCF fail)"],
        ["Mar 1–2", "SNN (Mar 1 est.), BOX (Mar 2)", "Tight-Base / Stage 2", "BOX FQ4 FY27"],
        ["Early/Mid-Mar", "BBY, DKS (early Mar); AVAV (early/mid); LEN (Mar 11 proj.); JBL (mid-Mar)", "Div / Beat-Raise / OS", "AVAV prior-yr Mar 10; JBL prior-yr Mar 18"],
        ["Mar 19 (Fri)", "Federal Continuing Resolution Funding Deadline", "Policy (GD)", "Defense appropriations & NDAA watch"],
        ["Mar 24 / Late Mar", "HTHT (Mar 24 est.); NAVN, CHWY, ACN (late Mar)", "Tight-Base / B&R / Div", "NAVN & CHWY prior-yr Mar 25"],
    ]
    cal_highlights = {
        0: (HEX_ICE, None),
        1: (HEX_ICE, None),
        8: (HEX_ICE, None),
    }
    add_styled_table(
        doc, cal_headers, cal_rows,
        col_widths=[1.05, 2.55, 1.25, 2.65],
        font_size=7.0,
        alignments=[WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.LEFT],
        row_highlights=cal_highlights,
        pad_v=12, pad_h=42
    )
    add_body(doc, "Dates not posted in source files: EIX (last report Oct 29), GLXY/DEI/MTDR (Insider), DINO/MPC/HIG/ALL/GDDY (Value-Quality), PAYX (Beat-and-Raise), and MGNI/LFST/NBIX/ARXS/AAON/FLR/CSGP/MWH (GARP). Near-term ex-dividend dates noted: MKC (Dec 28), DOX/BMY/FITB (Dec 31), CSCO (Jan 4), EIX (Jan 7), ACN (Jan 13).", size=7.5, color=STEEL, italic=True, space_after=4)

    # =========================================================================
    # SECTION 13: SOURCES & METHODOLOGICAL NOTES APPENDIX
    # =========================================================================
    add_section_heading(doc, "Appendix: Data Sources & Methodological Notes", space_before=6)

    src_headers = ["Screen", "Primary Data Sources Cited"]
    src_rows = [
        ["Oversold S&P 500", "Wikipedia S&P 500 list (503 tickers); Yahoo Finance chart API via yfinance (2y daily unadjusted); Finviz RSI screener; company releases (LEN Dec 16, CRM Dec 2), Fool transcript, Benzinga, Bloomberg, AnaChart, GuruFocus, nextearningsdate.com."],
        ["C-Suite Insider Buying", "OpenInsider screener (code P, 31d, 1,563 rows); SEC EDGAR raw Form 4 XML filings (verified aff10b5One=0 & footnotes); Yahoo Finance (yfinance) intraday prices; stockanalysis.com market cap cross-check."],
        ["Sector Leaders", "SSGA daily holdings files (XLC, XLK, XLI as of Dec 23); Yahoo Finance chart API (adjusted close for total return); stockanalysis.com price cross-check; yfinance & MarketBeat earnings; SiliconANGLE, TIKR, Markets Daily, Weiss, PANW/GD releases, TradingKey, Benzinga, TipRanks, GuruFocus, Quartr, AInvest, Zacks, CRFB, Reuters."],
        ["Value-Quality", "Finviz screener (views 111/121/161/171); stockanalysis.com quarterly income/cash-flow & statistics; SEC EDGAR XBRL companyfacts & 10-Q/8-K filings (buyback verification); Yahoo Finance chart API (query2); Allstate Newsroom."],
        ["Momentum Breakout", "Nasdaq Trader symbol directories (nasdaqlisted.txt, otherlisted.txt — 5,743 symbols); Yahoo Finance (yfinance & chart API); Finviz screener & quote pages; Business Wire & GlobeNewswire releases (SGRY proxy/merger/Q3, CRCT, WEN, CSCO)."],
        ["Beat-and-Raise Gap", "Digrin daily earnings calendars, Finviz earningsdate screener, InvestingData calendars; Yahoo Finance chart API; SEC EDGAR 8-K Exhibit 99.1 (guidance verification); TheFly (via StockAnalysis), 24/7 Wall St, GuruFocus, AlphaStreet, AllInvestView; Fed & 2027 macro calendars."],
        ["Stage 2 Pullback", "Finviz screener (479 names); Yahoo Finance 2y daily bars & earnings calendar (yfinance); stockanalysis.com quote/forecast; pricetargets.com; Defense World / Markets Daily (MarketBeat); Longbridge; BLS & Federal Reserve calendars."],
        ["GARP + Moat", "Finviz screener (geo_usa, views 121/161/171 — 4,226 tickers; PEG = Fwd P/E / 3–5y EPS growth); Yahoo Finance (yfinance adjusted closes, earnings_estimate); stockanalysis.com forecast/statistics; SEC EDGAR 8-Ks for all 9 finalists & CART."],
        ["Dividend Growth + FCF", "stockanalysis.com Aristocrats list (69), statistics, quarterly cash-flow/income & dividend history; Dividend Growth Investor 2026 Champions xlsx (membership only); dividendstocks.com Contenders list (272); SEC EDGAR XBRL companyfacts; Yahoo Finance (yfinance); KMB 8-K & GPC PR Newswire."],
        ["Tight-Base Breakout", "Finviz screener (mid+large, ADV >1M); Yahoo Finance daily bars (refreshed after 1:01 PM ET for Dec 24 close); stockanalysis.com quote/stats; MarketBeat & TipRanks earnings estimates; Tickeron, IBTimes Australia, BLS & Fed calendars; Reuters/Seeking Alpha/BioPharma Dive deal reports."],
    ]
    add_styled_table(
        doc, src_headers, src_rows,
        col_widths=[1.45, 6.05],
        font_size=6.9,
        alignments=[WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.LEFT],
        pad_v=12, pad_h=42
    )

    add_sub_heading(doc, "Key Methodological Caveats Preserved From Source Files", space_before=5, space_after=2)
    add_bullet(doc, "Half-Day Session & Volume: ", "Dec 24 closed at 1:00 PM ET. Nine screens reflect intraday prints (~12:34–12:55 PM ET); Tight-Base uses official Dec 24 closes. Average-volume metrics exclude today's partial session.", size=7.6)
    add_bullet(doc, "Cross-Source Metric Divergences: ", "Wilder RSI (alpha=1/14, Finviz standard) differs materially from Cutler simple RSI (Oversold screen). ROIC formulas differ between stockanalysis and Finviz (Value-Quality). PEG differs sharply across Finviz, stockanalysis, and Yahoo (GARP — Finviz used as screen source).", size=7.6)
    add_bullet(doc, "Cash-Flow & Payout Accounting: ", "Insurer OCF includes premium float (HIG, ALL). PRU, PNC, and RF do not report separate capex (OCF shown as upper bound). FITB uses total dividends including preferred. KMB, MKC, and MDT GAAP payouts (<60%) are depressed by one-time gains.", size=7.6)

    out_docx = "/workspace/strategy-scout-research/reports/scan-summary-2026-12-24.docx"
    doc.save(out_docx)
    print(f"Saved {out_docx}")


if __name__ == "__main__":
    build_document()
