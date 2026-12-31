"""Generate the editable XAUUSD report in source or local snapshot mode."""

import argparse
import base64
import gzip
import json
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

HERE = Path(__file__).resolve().parent
TYPES = {
    "s": ("string", "type text"), "d": ("dateTime", "type date"),
    "i": ("int64", "Int64.Type"), "n": ("double", "type number"), "b": ("boolean", "type logical"),
}
TABLES = {
    "Calendar": {"trade_date": "d", "weekday": "s", "regime": "s"},
    "Period": {"regime": "s"},
    "Session": {"session": "s"},
    "SessionDaily": {"trade_date": "d", "session": "s", "valid_session": "b",
                     "range_per_hour": "n", "rv_per_sqrt_hour": "n"},
    "RiskDaily": {"trade_date": "d", "daily_log_return": "n", "price_index": "n",
                  "drawdown": "n", "rolling_30d_vol": "n"},
    "MonthReturn": {"regime": "s", "year": "i", "month": "i", "n_days": "i", "monthly_return": "n"},
}
FILES = {"SessionDaily": "warehouse_sessions.csv", "RiskDaily": "daily_risk.csv", "MonthReturn": "monthly_returns.csv"}
PERCENT, COUNT = "0.00%", "#,0"
MEASURES = {
    "SessionDaily": {
        "Session days": ("COUNTROWS(SessionDaily)", COUNT),
        "Trading dates": ("DISTINCTCOUNT(SessionDaily[trade_date])", COUNT),
        "Range per quoted hour": ("AVERAGE(SessionDaily[range_per_hour])", "0.00"),
        "Volatility per sqrt hour": ("AVERAGE(SessionDaily[rv_per_sqrt_hour])", "0.000%"),
    },
    "RiskDaily": {
        "Daily returns": ("COUNT(RiskDaily[daily_log_return])", COUNT),
        "Indexed close": ("MAX(RiskDaily[price_index])", "0.0"),
        "Peak drawdown": ("MIN(RiskDaily[drawdown])", PERCENT),
        "Rolling volatility": ("MAX(RiskDaily[rolling_30d_vol])", PERCENT),
        "Annualized volatility": (
            "IF([Daily returns] >= 2, STDEV.S(RiskDaily[daily_log_return]) * SQRT(252))", PERCENT,
        ),
        "95% VaR": (
            "PERCENTILEX.INC(FILTER(RiskDaily, NOT ISBLANK(RiskDaily[daily_log_return])), "
            "RiskDaily[daily_log_return], 0.05)", PERCENT,
        ),
        "95% expected shortfall": (
            "VAR LossCut = [95% VaR] RETURN AVERAGEX(FILTER(RiskDaily, "
            "NOT ISBLANK(RiskDaily[daily_log_return]) && RiskDaily[daily_log_return] <= LossCut), "
            "RiskDaily[daily_log_return])", PERCENT,
        ),
    },
    "MonthReturn": {
        "Monthly return": ("SELECTEDVALUE(MonthReturn[monthly_return])", PERCENT),
        "Month sample days": ("SUM(MonthReturn[n_days])", COUNT),
    },
}
NAVY, BLUE, SLATE, AMBER = "#172B4D", "#2563EB", "#64748B", "#B45309"
SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/"


def write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content + "\n", encoding="utf-8")


def dump(path: Path, content: dict) -> None:
    write(path, json.dumps(content, indent=2, ensure_ascii=False))


def input_expression(name: str, data: Path, snapshot: bool, years: tuple[int, int, int]) -> str:
    start, split, end = years
    if name == "Calendar":
        return (
            f'let Start = #date({start}, 1, 1), Stop = #date({end}, 12, 31), '
            'Days = List.Dates(Start, Duration.Days(Stop-Start)+1, #duration(1,0,0,0)), '
            'TableOfDates = Table.FromList(Days, Splitter.SplitByNothing(), type table [trade_date=date]), '
            'Weekday = Table.AddColumn(TableOfDates, "weekday", each Date.DayOfWeekName([trade_date], "en-US"), type text), '
            f'Regime = Table.AddColumn(Weekday, "regime", each if Date.Year([trade_date]) < {split} '
            f'then "Before {split}" else "{split} onward", type text) in Regime'
        )
    if name == "Period":
        return f'#table(type table [regime=text], {{{{"Before {split}"}}, {{"{split} onward"}}}})'
    if name == "Session":
        return '#table(type table [session=text], {{"Asia"}, {"London_Only"}, {"Overlap"}, {"NewYork_Only"}})'
    if snapshot:
        encoded = base64.b64encode(gzip.compress((data/FILES[name]).read_bytes(), mtime=0)).decode("ascii")
        binary = f'Binary.Decompress(Binary.FromText("{encoded}", BinaryEncoding.Base64), Compression.GZip)'
    else:
        binary = f'File.Contents(DataFolder & "\\{FILES[name]}")'
    kinds = ", ".join(f'{{"{col}", {TYPES[code][1]}}}' for col, code in TABLES[name].items())
    expression = (
        f'let Header = Table.PromoteHeaders(Csv.Document({binary}, [Delimiter=",",Encoding=65001])), '
        'Nulls = Table.ReplaceValue(Header, "", null, Replacer.ReplaceValue, Table.ColumnNames(Header)), '
        f'Typed = Table.TransformColumnTypes(Nulls, {{{kinds}}}, "en-US")'
    )
    return expression + (
        ' in Table.SelectRows(Typed, each [valid_session] = true)' if name == "SessionDaily" else ' in Typed'
    )


def model(root: Path, data: Path, snapshot: bool, years: tuple[int, int, int]) -> None:
    model_dir = root / "Gold.SemanticModel"
    tmdl = model_dir / "definition"
    dump(model_dir / "definition.pbism", {"version": "4.2", "settings": {}})
    write(tmdl/"database.tmdl", "database\n\tcompatibilityLevel: 1606")
    write(tmdl/"model.tmdl", "model Model\n\tculture: en-US\n"
          "\tdefaultPowerBIDataSourceVersion: powerBI_V3\n\tsourceQueryCulture: en-US\n"
          "\nannotation __PBI_TimeIntelligenceEnabled = 0\n\n"
          + "\n".join(f"ref table {name}" for name in TABLES))
    if not snapshot:
        write(tmdl/"expressions.tmdl", 'expression DataFolder = "C:\\XAUUSD\\summary" '
              'meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]')
    for table, columns in TABLES.items():
        lines = [f"table {table}"]
        if table == "Calendar":
            lines.append("\tdataCategory: Time")
        for name, (dax, format_string) in MEASURES.get(table, {}).items():
            lines.extend(("", f"\tmeasure '{name}' = {dax}", f"\t\tformatString: {format_string}"))
        for column, code in columns.items():
            lines.extend(("", f"\tcolumn {column}", f"\t\tdataType: {TYPES[code][0]}",
                          "\t\tsummarizeBy: none", f"\t\tsourceColumn: {column}"))
            if code == "d":
                lines.append("\t\tformatString: dd MMM yyyy")
            if table == "Calendar" and column == "trade_date":
                lines.append("\t\tisKey")
        lines.extend(("", f"\tpartition {table} = m", "\t\tmode: import",
                      f"\t\tsource = {input_expression(table, data, snapshot, years)}"))
        write(tmdl/"tables"/f"{table}.tmdl", "\n".join(lines))
    links = [
        ("SessionDaily", "Calendar", "trade_date"), ("SessionDaily", "Session", "session"),
        ("RiskDaily", "Calendar", "trade_date"), ("Calendar", "Period", "regime"),
        ("MonthReturn", "Period", "regime"),
    ]
    write(tmdl/"relationships.tmdl", "\n\n".join(
        f"relationship {uuid5(NAMESPACE_URL, 'gold-'+source+target)}\n"
        f"\tfromColumn: {source}.{column}\n\ttoColumn: {target}.{column}"
        for source, target, column in links
    ))


def literal(value: str | int | bool) -> dict:
    if isinstance(value, bool):
        text = str(value).lower()
    elif isinstance(value, int):
        text = f"{value}D"
    else:
        text = "'" + value.replace("'", "''") + "'"
    return {"expr": {"Literal": {"Value": text}}}


def style(**properties: object) -> list[dict]:
    return [{"properties": properties}]


def color(hex_value: str) -> dict:
    return {"solid": {"color": literal(hex_value)}}


def field(table: str, name: str, label: str | None = None) -> dict:
    kind = "Measure" if name in MEASURES.get(table, {}) else "Column"
    return {"field": {kind: {"Expression": {"SourceRef": {"Entity": table}}, "Property": name}},
            "queryRef": f"{table}.{name}", "nativeQueryRef": label or name, "active": True}


def visual(definition: Path, page: str, key: str, kind: str, title: str,
           box: tuple[int, int, int, int], wells: dict | None = None,
           objects: dict | None = None, sort: dict | None = None) -> None:
    name = uuid5(NAMESPACE_URL, "gold-" + page + key).hex[:20]
    x, y, width, height = box
    body = {"visualType": kind, "visualContainerObjects": {
        "title": style(show=literal(bool(title)), text=literal(title), bold=literal(True),
                       fontSize=literal(14), fontFamily=literal("Segoe UI"), fontColor=color(NAVY)),
        "subTitle": style(show=literal(False)),
        "background": style(show=literal(kind != "textbox"), color=color("#FFFFFF")),
        "border": style(show=literal(kind != "textbox"), radius=literal(5), color=color("#DDE4ED")),
    }}
    if wells:
        body["query"] = {"queryState": {role: {"projections": values} for role, values in wells.items()}}
    if sort:
        body["query"]["sortDefinition"] = {
            "sort": [{"field": sort["field"], "direction": "Ascending"}], "isDefaultSort": False,
        }
    if objects:
        body["objects"] = objects
    dump(definition/"pages"/page/"visuals"/name/"visual.json", {
        "$schema": SCHEMA+"visualContainer/2.5.0/schema.json", "name": name,
        "position": {"x": x, "y": y, "width": width, "height": height, "z": y*2000+x},
        "visual": body,
    })


def text_block(definition: Path, page: str, key: str, lines: list[tuple[str, int]], y: int) -> None:
    paragraphs = [{"textRuns": [{"value": value, "textStyle": {
        "fontSize": f"{size}pt", "fontFamily": "Segoe UI",
        "color": NAVY if size > 16 else SLATE, "fontWeight": "bold" if size > 16 else "normal",
    }}]} for value, size in lines]
    visual(definition, page, key, "textbox", "", (24, y, 1314, 67 if len(lines) > 1 else 32),
           objects={"general": style(paragraphs=paragraphs)})


def dashboard(definition: Path, years: tuple[int, int, int]) -> None:
    start, _, end = years
    pages = [("sessions", "Sessions"), ("risk", "Risk & seasonality")]
    for page, label in pages:
        dump(definition/"pages"/page/"page.json", {
            "$schema": SCHEMA+"page/2.2.0/schema.json", "name": page, "displayName": label,
            "displayOption": "FitToPage", "height": 1030, "width": 1360,
        })
    dump(definition/"pages"/"pages.json", {
        "$schema": SCHEMA+"pagesMetadata/1.0.0/schema.json", "pageOrder": [p for p, _ in pages],
        "activePageName": "sessions",
    })
    sessions, risk = "SessionDaily", "RiskDaily"
    period = field("Period", "regime")
    session = field("Session", "session", "Session")
    day = field("Calendar", "trade_date", "UTC date")
    weekday = field("Calendar", "weekday", "Weekday")
    configurations = {
        "sessions": ("XAUUSD volatility by trading session", sessions,
                     ["Session days", "Trading dates", "Range per quoted hour", "Volatility per sqrt hour"],
                     [("UTC date", day), ("Session", session), ("Year group", period)]),
        "risk": ("XAUUSD tail risk and seasonality", risk,
                 ["Daily returns", "Annualized volatility", "95% VaR", "95% expected shortfall"],
                 [("UTC date (daily views)", day), ("Year group", period)]),
    }
    for page, (title, table, cards, filters) in configurations.items():
        text_block(definition, page, "title", [(title, 25),
                   (f"HistData bid quotes, {start} to {end}. Time is grouped by UTC date.", 11)], 12)
        for index, name in enumerate(cards):
            visual(definition, page, f"card-{index}", "card", name, (24+index*332, 87, 318, 100),
                   {"Data": [field(table, name)]}, {"labels": style(fontSize=literal(25),
                   labelDisplayUnits=literal(1), color=color(NAVY)), "categoryLabels": style(show=literal(False))})
        for index, (label, selected) in enumerate(filters):
            visual(definition, page, f"filter-{index}", "slicer", label, (24+index*332, 200, 318, 100),
                   {"Values": [selected]}, {"data": style(mode=literal("Between" if index==0 else "Dropdown")),
                   "header": style(show=literal(False))})
    ses_rv = field(sessions, "Volatility per sqrt hour")
    ses_range = field(sessions, "Range per quoted hour")
    nums = field(sessions, "Session days")
    visual(definition, "sessions", "ranges", "barChart", "Which session has the largest hourly bid range?",
           (24,316,650,310), {"Category":[session], "Y":[ses_range], "Tooltips":[nums]},
           {"dataPoint":style(fill=color(BLUE))})
    visual(definition, "sessions", "rv", "barChart", "Which session has the highest normalized volatility?",
           (688,316,650,310), {"Category":[session], "Y":[ses_rv], "Tooltips":[nums]},
           {"dataPoint":style(fill=color(AMBER))})
    heat = {
        "Input": {"SelectRef": {"ExpressionName": ses_rv["queryRef"]}},
        "FillRule": {"linearGradient2": {
            "min": {"color": literal("#F6F8FB")["expr"]},
            "max": {"color": literal("#EAA656")["expr"]},
        }},
    }
    visual(definition, "sessions", "weekday", "pivotTable", "How does session volatility vary by weekday?",
           (24,640,1314,329), {"Rows":[weekday], "Columns":[session], "Values":[ses_rv, nums]}, {
               "values": [{
                   "properties": {"backColor": {"solid": {"color": {"expr": {"FillRule": heat}}}}},
                   "selector": {"data": [{"dataViewWildcard": {"matchingOption": 1}}],
                                "metadata": ses_rv["queryRef"]},
               }],
               "totals": style(columnGrandTotals=literal(False)),
           })
    text_block(definition, "sessions", "scope", [
        ("USD per troy ounce for hourly range. Volatility uses returns across gaps of five minutes or less.", 11)
    ], 983)
    for index, (key, name, title, box) in enumerate([
        ("price", "Indexed close", "How did the indexed bid close evolve?", (24,316,725,365)),
        ("drawdown", "Peak drawdown", "How deep were the peak-to-trough declines?", (763,316,575,178)),
        ("rolling", "Rolling volatility", "When did 30-trading-day volatility rise?", (763,503,575,178)),
    ]):
        visual(definition, "risk", key, "lineChart", title, box,
               {"Category":[day], "Y":[field(risk, name)]}, {
               "dataPoint":style(fill=color(AMBER if index==1 else BLUE))}, day)
    visual(definition, "risk", "monthly", "pivotTable", "Which months had gains or losses across years?",
           (24,695,1314,274), {"Rows":[field("MonthReturn","month","Month")],
           "Columns":[field("MonthReturn","year","Year")],
           "Values":[field("MonthReturn","Monthly return"), field("MonthReturn","Month sample days")]},
           {"subTotals":style(rowSubtotals=literal(False),columnSubtotals=literal(False)),
            "totals":style(rowGrandTotals=literal(False),columnGrandTotals=literal(False))})
    text_block(definition, "risk", "scope", [
        ("VaR and expected shortfall are signed daily log returns. Drawdown uses the full-history running peak.", 11)
    ], 983)


def report(root: Path, years: tuple[int, int, int]) -> None:
    rpt = root / "Gold.Report"
    definition = rpt / "definition"
    dump(root/"Gold.pbip", {"version":"1.0","artifacts":[{"report":{"path":rpt.name}}]})
    dump(rpt/"definition.pbir", {"version":"4.0","datasetReference":{"byPath":{"path":"../Gold.SemanticModel"}}})
    dump(definition/"version.json", {"$schema":SCHEMA+"versionMetadata/1.0.0/schema.json","version":"2.0.0"})
    theme, base = "Gold-Minimalist-Consulting.json", "Fluent2-CY26SU12"
    dump(rpt/"StaticResources"/"RegisteredResources"/theme, {
        "name":"Gold market Minimalist Consulting", "dataColors":[BLUE,SLATE,"#8BA6CC",AMBER],
        "foreground":NAVY,"background":"#FFFFFF","tableAccent":BLUE,"bad":AMBER,
    })
    versions = {"visual":"2.16.0","report":"3.5.0","page":"2.4.0"}
    dump(definition/"report.json", {
        "$schema":SCHEMA+"report/3.5.0/schema.json",
        "themeCollection":{
            "baseTheme":{"name":base,"type":"SharedResources","reportVersionAtImport":versions},
            "customTheme":{"name":theme,"type":"RegisteredResources","reportVersionAtImport":versions},
        },
        "resourcePackages":[
            {"name":"SharedResources","type":"SharedResources","items":[
                {"name":base,"path":f"BaseThemes/{base}.json","type":"BaseTheme"}]},
            {"name":"RegisteredResources","type":"RegisteredResources","items":[
                {"name":theme,"path":theme,"type":"CustomTheme"}]},
        ],
        "settings":{"exportDataMode":"AllowSummarized"},
    })
    dashboard(definition, years)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--destination", type=Path, default=HERE)
    parser.add_argument("--summary", type=Path, default=HERE.parent/"data/local/summary")
    parser.add_argument("--snapshot", action="store_true", help="Embed local derived research data.")
    args = parser.parse_args()
    start, split, end = 2020, 2023, 2025
    if (args.summary/"results.json").exists():
        result = json.loads((args.summary/"results.json").read_text(encoding="utf-8"))
        start, end = result["years"]
        split = result["split_year"]
    periods = (start, split, end)
    model(args.destination, args.summary, args.snapshot, periods)
    report(args.destination, periods)


if __name__ == "__main__":
    main()
