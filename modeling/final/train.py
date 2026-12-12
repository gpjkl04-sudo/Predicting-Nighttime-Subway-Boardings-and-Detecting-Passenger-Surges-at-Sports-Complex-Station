from base import compare as lib
import sys,json,hashlib
from pathlib import Path
import numpy as np, pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from concurrent.futures import ProcessPoolExecutor
ROOT=Path(__file__).resolve().parent
G=lib.G
cases={
'전체':[], 'KBO 전체 제외':[G]+lib.TEAM+lib.CTX,
'경기 수만':lib.TEAM+lib.CTX,
'경기 수와 시간대':lib.TEAM+[lib.CTX[3]],
'팀 전체 제외':lib.TEAM,
'시각 관련 전체 제외':lib.CTX,
'시간대 3개 제외':lib.CTX[:3],
'시각 추정 표시 제외':[lib.CTX[3]],
'홈팀 제외':lib.TEAM[:10],
'원정팀 제외':lib.TEAM[10:],
'경기 수 제외':[G],
'경기 수와 홈팀':lib.TEAM[10:]+lib.CTX,
'경기 수와 원정팀':lib.TEAM[:10]+lib.CTX,
}
splits=[('2024-01-01','2024-06-30'),('2024-07-01','2024-12-30'),('2025-01-01','2026-06-30')]
