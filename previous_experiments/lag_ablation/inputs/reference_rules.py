"""Retained rule estimates; handbook publication times are not verified."""
HOLIDAYS={2023:'05-05 05-27 05-29 06-06 08-15 09-28 09-29 09-30 10-02 10-03 10-09',2024:'04-10 05-05 05-06 05-15 06-06 08-15 09-16 09-17 09-18 10-01 10-03 10-09',2025:'05-05 05-06 06-03 06-06 08-15 10-03 10-05 10-06 10-07 10-08 10-09'}

def estimated_time(day,n):
    # Annual handbook rules; exact source publication times are unverified.
    holiday=day.strftime('%m-%d') in HOLIDAYS[day.year].split()
    weekend=day.dayofweek>=5 or holiday
    if n==2:return ['14:00','17:00'] if weekend else ['15:00','18:30']
    if day.strftime('%Y-%m-%d') in ['2023-04-01','2023-04-02','2024-03-23','2024-03-24','2025-03-22','2025-03-23'] or day.strftime('%m-%d')=='05-05':return ['14:00']
    if not weekend:return ['18:30']
    sunday=day.dayofweek==6 or holiday
    if day.month in [7,8]:return ['18:00' if not sunday or day.year==2025 else '17:00']
    return ['17:00' if not sunday or day.month==6 else '14:00']
