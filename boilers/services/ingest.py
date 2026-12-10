"""CSV / Excel upload handling for the 'Upload data' screen. Maps flexible column names onto BoilerReading
fields (the reference dashboard's 'Check the columns' table), fills small gaps, and flags problems instead
of silently guessing.
"""
from __future__ import annotations

import pandas as pd
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from ..models import BoilerReading, UploadBatch
from .constants import READING_FIELDS

# incoming column name (lowercased, non-alnum stripped) -> model field
COLUMN_ALIASES = {
    "timestamp": "timestamp", "time": "timestamp", "datetime": "timestamp",
    "steamtph": "steam_flow_tph", "steamflowtph": "steam_flow_tph", "steam_tph": "steam_flow_tph",
    "steampressurebar": "steam_pressure_bar", "steampressurebarg": "steam_pressure_bar", "pressurebar": "steam_pressure_bar",
    "steamtempc": "steam_temp_c", "steamtemperaturec": "steam_temp_c",
    "drumlevelpct": "drum_level_pct", "drumlevel": "drum_level_pct",
    "feedwaterflowtph": "feedwater_flow_tph", "feedwatertph": "feedwater_flow_tph",
    "fuelflow": "fuel_flow", "fuelkgh": "fuel_flow", "coalkgh": "fuel_flow", "fuelnm3h": "fuel_flow",
    "furnacedraft": "furnace_draft", "draftpa": "furnace_draft",
    "stacktempc": "flue_temp_c", "fluetempc": "flue_temp_c", "fluegastempc": "flue_temp_c",
    "o2pct": "o2_pct", "oxygenpct": "o2_pct",
    "comgnm3": "co_mgnm3", "co": "co_mgnm3",
    "noxmgnm3": "nox_mgnm3", "nox": "nox_mgnm3",
    "so2mgnm3": "so2_mgnm3", "so2": "so2_mgnm3",
    "conductivityuscm": "conductivity_uscm", "conductivity": "conductivity_uscm",
    "vibrationmms": "vibration_mms", "vibration": "vibration_mms",
    "auxiliarykw": "auxiliary_kw", "auxpower": "auxiliary_kw", "auxiliarypowerkw": "auxiliary_kw",
    "operatingstate": "operating_state", "state": "operating_state",
}


def _normalize(col: str) -> str:
    return "".join(ch for ch in col.lower() if ch.isalnum())


def read_table(django_file) -> pd.DataFrame:
    name = django_file.name.lower()
    if name.endswith((".xlsx", ".xls")):
        return pd.read_excel(django_file)
    return pd.read_csv(django_file)


def map_columns(df: pd.DataFrame) -> tuple[dict, list]:
    mapping, warnings = {}, []
    for col in df.columns:
        field = COLUMN_ALIASES.get(_normalize(col))
        if field:
            mapping[col] = field
        else:
            warnings.append(f"Column '{col}' was not recognized and is ignored.")
    if "timestamp" not in mapping.values():
        warnings.append("No timestamp column found; rows will be spaced evenly ending now.")
    known_useful = {v for v in mapping.values() if v != "timestamp"}
    missing = [f for f in READING_FIELDS if f not in known_useful]
    if missing:
        warnings.append(f"No column found for: {', '.join(missing)}. Those fields will be left blank.")
    return mapping, warnings


def ingest_dataframe(boiler, df: pd.DataFrame, mapping: dict, file_name: str, user=None) -> UploadBatch:
    _, warnings = map_columns(df)
    n = len(df)
    now = timezone.now()
    readings = []
    for i, (_, row) in enumerate(df.iterrows()):
        ts = None
        ts_col = next((c for c, f in mapping.items() if f == "timestamp"), None)
        if ts_col is not None:
            raw = row[ts_col]
            ts = parse_datetime(str(raw)) if not isinstance(raw, pd.Timestamp) else raw.to_pydatetime()
            if ts and timezone.is_naive(ts):
                ts = timezone.make_aware(ts)
        if ts is None:
            ts = now - pd.Timedelta(minutes=(n - i))

        kwargs = dict(boiler=boiler, timestamp=ts, source="upload", data_status="measured")
        for col, field in mapping.items():
            if field == "timestamp":
                continue
            val = row[col]
            if field == "operating_state":
                kwargs[field] = str(val).strip().lower().replace(" ", "_") if pd.notna(val) else "normal"
            else:
                kwargs[field] = float(val) if pd.notna(val) else None
        readings.append(BoilerReading(**kwargs))

    batch = UploadBatch.objects.create(
        boiler=boiler, uploaded_by=user, file_name=file_name, row_count=len(readings),
        column_map=mapping, warnings=warnings, status="checked",
    )
    for r in readings:
        r.upload_batch = batch
    BoilerReading.objects.bulk_create(readings, batch_size=500)
    batch.status = "analyzed"
    batch.save(update_fields=["status"])
    return batch
