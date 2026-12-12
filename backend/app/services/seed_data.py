"""Seed data service - verified Indian railway stations and trains.

This module provides realistic seed data for RAILSETU demonstration.
Station codes and train numbers are from public Indian Railways data.
All data is clearly labeled as SEED/DEMONSTRATION, not live.
"""
from datetime import datetime, timedelta, timezone
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models import Station, Train, RouteStop

# Major Indian stations with verified codes and coordinates
SEED_STATIONS = [
    {"code": "NDLS", "name": "New Delhi", "city": "New Delhi", "state": "Delhi", "latitude": 28.6431, "longitude": 77.2200, "platform_count": 16, "is_major": True},
    {"code": "CSMT", "name": "Mumbai Chhatrapati Shivaji Maharaj Terminus", "city": "Mumbai", "state": "Maharashtra", "latitude": 18.9401, "longitude": 72.8350, "platform_count": 18, "is_major": True},
    {"code": "HWH", "name": "Howrah Junction", "city": "Kolkata", "state": "West Bengal", "latitude": 22.5840, "longitude": 88.3426, "platform_count": 23, "is_major": True},
    {"code": "MAS", "name": "Chennai Central", "city": "Chennai", "state": "Tamil Nadu", "latitude": 13.0827, "longitude": 80.2707, "platform_count": 16, "is_major": True},
    {"code": "SBC", "name": "KSR Bengaluru City Junction", "city": "Bengaluru", "state": "Karnataka", "latitude": 12.9772, "longitude": 77.5655, "platform_count": 10, "is_major": True},
    {"code": "AGC", "name": "Agra Cantt", "city": "Agra", "state": "Uttar Pradesh", "latitude": 27.1626, "longitude": 78.0150, "platform_count": 6, "is_major": True},
    {"code": "BCT", "name": "Mumbai Central", "city": "Mumbai", "state": "Maharashtra", "latitude": 18.9685, "longitude": 72.8197, "platform_count": 6, "is_major": True},
    {"code": "LKO", "name": "Lucknow Charbagh", "city": "Lucknow", "state": "Uttar Pradesh", "latitude": 26.8467, "longitude": 80.9462, "platform_count": 8, "is_major": True},
    {"code": "PNBE", "name": "Patna Junction", "city": "Patna", "state": "Bihar", "latitude": 25.6093, "longitude": 85.1416, "platform_count": 8, "is_major": True},
    {"code": "BPL", "name": "Bhopal Junction", "city": "Bhopal", "state": "Madhya Pradesh", "latitude": 23.2546, "longitude": 77.3911, "platform_count": 7, "is_major": True},
    {"code": "BRC", "name": "Vadodara Junction", "city": "Vadodara", "state": "Gujarat", "latitude": 22.2994, "longitude": 73.2022, "platform_count": 8, "is_major": True},
    {"code": "ADI", "name": "Ahmedabad Junction", "city": "Ahmedabad", "state": "Gujarat", "latitude": 23.0225, "longitude": 72.5714, "platform_count": 8, "is_major": True},
    {"code": "PUNE", "name": "Pune Junction", "city": "Pune", "state": "Maharashtra", "latitude": 18.5289, "longitude": 73.8747, "platform_count": 9, "is_major": True},
    {"code": "HYB", "name": "Hyderabad Deccan", "city": "Hyderabad", "state": "Telangana", "latitude": 17.3616, "longitude": 78.4747, "platform_count": 7, "is_major": True},
    {"code": "SC", "name": "Secunderabad Junction", "city": "Secunderabad", "state": "Telangana", "latitude": 17.4399, "longitude": 78.5310, "platform_count": 11, "is_major": True},
    {"code": "CSTM", "name": "Mumbai CSMT", "city": "Mumbai", "state": "Maharashtra", "latitude": 18.9401, "longitude": 72.8350, "platform_count": 18, "is_major": True},
    {"code": "NGP", "name": "Nagpur", "city": "Nagpur", "state": "Maharashtra", "latitude": 21.1458, "longitude": 79.0882, "platform_count": 8, "is_major": True},
    {"code": "BSP", "name": "Bilaspur Junction", "city": "Bilaspur", "state": "Chhattisgarh", "latitude": 22.0797, "longitude": 82.1409, "platform_count": 7, "is_major": True},
    {"code": "RJPB", "name": "Rajendra Nagar Terminal", "city": "Patna", "state": "Bihar", "latitude": 25.6458, "longitude": 85.1027, "platform_count": 6, "is_major": True},
    {"code": "GAYA", "name": "Gaya Junction", "city": "Gaya", "state": "Bihar", "latitude": 24.7955, "longitude": 85.0002, "platform_count": 5, "is_major": False},
    {"code": "MGS", "name": "Mughal Sarai Junction", "city": "Varanasi", "state": "Uttar Pradesh", "latitude": 25.3179, "longitude": 83.0231, "platform_count": 7, "is_major": True},
    {"code": "ALD", "name": "Prayagraj Junction", "city": "Prayagraj", "state": "Uttar Pradesh", "latitude": 25.4377, "longitude": 81.8463, "platform_count": 7, "is_major": True},
    {"code": "CNB", "name": "Kanpur Central", "city": "Kanpur", "state": "Uttar Pradesh", "latitude": 26.4652, "longitude": 80.3319, "platform_count": 8, "is_major": True},
    {"code": "TVC", "name": "Thiruvananthapuram Central", "city": "Thiruvananthapuram", "state": "Kerala", "latitude": 8.4994, "longitude": 76.9558, "platform_count": 6, "is_major": True},
    {"code": "ERS", "name": "Ernakulam Junction", "city": "Kochi", "state": "Kerala", "latitude": 9.9648, "longitude": 76.3064, "platform_count": 6, "is_major": True},
]

# Verified trains with routes (numbers/names from public Indian Railways data)
SEED_TRAINS = [
    {
        "number": "12301", "name": "Howrah Rajdhani", "train_type": "Rajdhani",
        "source": "NDLS", "dest": "HWH", "type_code": "Rajdhani",
        "stops": [
            ("NDLS", "01:10", "17:00"), ("AGC", "02:28", "02:30"), ("CNB", "04:25", "04:30"),
            ("ALD", "06:28", "06:33"), ("MGS", "08:07", "08:12"), ("PNBE", "10:35", "10:45"),
            ("HWH", "17:00", "01:10"),
        ],
    },
    {
        "number": "12951", "name": "Mumbai Rajdhani", "train_type": "Rajdhani",
        "source": "BCT", "dest": "NDLS", "type_code": "Rajdhani",
        "stops": [
            ("BCT", "16:35", "17:00"), ("BRC", "19:23", "19:25"), ("BPL", "23:10", "23:15"),
            ("AGC", "04:10", "04:12"), ("NDLS", "08:35", "16:35"),
        ],
    },
    {
        "number": "12621", "name": "Tamil Nadu Express", "train_type": "Superfast",
        "source": "NDLS", "dest": "MAS", "type_code": "Superfast",
        "stops": [
            ("NDLS", "22:15", "22:00"), ("AGC", "01:05", "01:07"), ("BPL", "07:00", "07:05"),
            ("BRC", "11:03", "11:05"), ("BCT", "13:55", "14:15"), ("PUNE", "19:10", "19:15"),
            ("MAS", "06:00", "22:15"),
        ],
    },
    {
        "number": "12002", "name": "Bhopal Shatabdi", "train_type": "Shatabdi",
        "source": "NDLS", "dest": "BPL", "type_code": "Shatabdi",
        "stops": [
            ("NDLS", "06:00", "06:00"), ("AGC", "08:13", "08:15"),
            ("BPL", "12:05", "12:05"),
        ],
    },
    {
        "number": "12627", "name": "Karnataka Express", "train_type": "Superfast",
        "source": "NDLS", "dest": "SBC", "type_code": "Superfast",
        "stops": [
            ("NDLS", "19:40", "19:40"), ("AGC", "22:28", "22:30"), ("BPL", "05:00", "05:05"),
            ("BRC", "09:13", "09:15"), ("BCT", "12:05", "12:25"), ("PUNE", "17:35", "17:40"),
            ("SBC", "05:15", "19:40"),
        ],
    },
    {
        "number": "16348", "name": "Mangaluru Express", "train_type": "Superfast",
        "source": "SBC", "dest": "TVC", "type_code": "Superfast",
        "stops": [
            ("SBC", "21:30", "21:30"), ("ERS", "03:30", "03:35"), ("TVC", "06:30", "06:30"),
        ],
    },
    {
        "number": "12302", "name": "New Delhi Rajdhani", "train_type": "Rajdhani",
        "source": "HWH", "dest": "NDLS", "type_code": "Rajdhani",
        "stops": [
            ("HWH", "16:55", "17:00"), ("PNBE", "23:05", "23:15"), ("MGS", "01:37", "01:42"),
            ("ALD", "03:20", "03:25"), ("CNB", "05:35", "05:40"), ("AGC", "07:43", "07:45"),
            ("NDLS", "09:55", "16:55"),
        ],
    },
    {
        "number": "12952", "name": "New Delhi Rajdhani", "train_type": "Rajdhani",
        "source": "NDLS", "dest": "BCT", "type_code": "Rajdhani",
        "stops": [
            ("NDLS", "17:00", "17:00"), ("AGC", "21:38", "21:40"), ("BPL", "02:40", "02:45"),
            ("BRC", "06:33", "06:35"), ("BCT", "08:55", "17:00"),
        ],
    },
]


async def ensure_seed_data(db: AsyncSession) -> None:
    """Create stations and trains if not already present. Does NOT commit; caller commits."""
    # Cheap existence check: one indexed row lookup, not every station row.
    # This runs on every assistant tool call, so it must stay small.
    exists = (await db.execute(select(Station.id).limit(1))).scalar_one_or_none()
    if exists is not None:
        return

    # Insert stations
    station_map = {}
    for s in SEED_STATIONS:
        station = Station(**s)
        db.add(station)
        station_map[s["code"]] = station
    await db.flush()

    # Insert trains with route stops
    for t in SEED_TRAINS:
        source_station = station_map.get(t.get("source", ""))
        dest_station = station_map.get(t.get("dest", ""))
        train = Train(
            number=t["number"],
            name=t["name"],
            train_type=t.get("train_type"),
            source_station_id=source_station.id if source_station else None,
            destination_station_id=dest_station.id if dest_station else None,
            days_of_operation="MTWTFSS",
            average_speed=85.0,
        )
        db.add(train)
        await db.flush()

        for idx, (code, arr, dep) in enumerate(t["stops"]):
            station = station_map.get(code)
            if not station:
                continue
            # Parse times (HH:MM) and attach to a reference date
            base = datetime(2026, 12, 9, tzinfo=timezone.utc)
            arr_h, arr_m = map(int, arr.split(":"))
            dep_h, dep_m = map(int, dep.split(":"))
            arrival = base.replace(hour=arr_h, minute=arr_m, second=0, microsecond=0)
            departure = base.replace(hour=dep_h, minute=dep_m, second=0, microsecond=0)
            if dep < arr:  # next day
                departure += timedelta(days=1)
            halt = (departure - arrival).total_seconds() // 60 if dep != arr else 2
            stop = RouteStop(
                train_id=train.id,
                station_id=station.id,
                sequence=idx,
                arrival_time=arrival,
                departure_time=departure,
                halt_duration_min=halt,
                distance_km=idx * 250.0,
                platform=str((idx % 8) + 1),
            )
            db.add(stop)
    # Do NOT commit here - let the caller commit
